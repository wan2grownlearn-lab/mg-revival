"""Local stand-in server for the Monster Galaxy client (personal, offline use).

Serves the original client files and answers the game's GSI requests.
Run:  py server.py   then open http://localhost:8000/play.html
"""
import json
import os
import sys
import time
import traceback
import urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import threading

GSI_LOCK = threading.Lock()

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import handlers  # noqa: E402
import movetext  # noqa: E402

GAME_DIR = os.path.join(os.path.dirname(HERE), "monster galaxy complete assets", "completo")
STATIC_DIR = os.path.join(HERE, "static")
LOG_PATH = os.environ.get("MG_LOG") or os.path.join(HERE, "gsi.log")  # MG_LOG: separate log for a test copy
PORT = int(os.environ.get("MG_PORT", "8000"))


def log(line):
    stamp = time.strftime("%H:%M:%S")
    text = f"[{stamp}] {line}"
    print(text, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(text + "\n")


_mtimes = {}


def reload_if_changed():
    """Pick up edits to the game-logic modules without restarting."""
    import importlib
    import gamedata
    import attacks
    import moga
    import world
    import quests
    import battle
    import neighbours
    import spins
    changed = False
    for mod in (movetext, attacks, world, moga, neighbours, spins, gamedata, quests, battle, handlers):
        mt = os.path.getmtime(mod.__file__)
        if _mtimes.get(mod.__name__, mt) != mt or changed:
            importlib.reload(mod)
            changed = True
        _mtimes[mod.__name__] = os.path.getmtime(mod.__file__)


CACHED_PREFIXES = ("/assets/", "/images/", "/data/")       # game files: kept for a week
REVALIDATE_PREFIXES = ("/Main.swf", "/ruffle/")             # may be updated: browser checks (cheap 304) each load
ITEMS_TXT = "/data/en/items.txt"                            # rewritten per request (spins.items_txt), never cached
ATTACKS_TXT = "/data/en/attacks.txt"                        # + text for moves that lack it (movetext.py), never cached


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        rel = path.lstrip("/")
        if rel == "assets/ui/storeRIGPrize_-1.swf":  # the Spin / Super Spin buttons (no set number): Claws of Rage
            rel = "assets/ui/storeRIGPrize_15.swf"
        # Our own files (launcher, Ruffle) win over game files.
        own = os.path.normpath(os.path.join(STATIC_DIR, rel))
        if own.startswith(STATIC_DIR) and os.path.isfile(own):
            return own
        game = os.path.normpath(os.path.join(GAME_DIR, rel))
        if game.startswith(GAME_DIR):
            return game
        return os.path.join(STATIC_DIR, "404")

    protocol_version = "HTTP/1.1"  # keep connections open: the game fetches hundreds of small files

    def end_headers(self):
        # Game files never change: let the browser keep them, so battles and screens don't re-download the
        # same pictures and sounds every time. Our own pages and all server replies stay uncached.
        path = urllib.parse.urlsplit(self.path).path
        cacheable = (self.command == "GET" and path.startswith(CACHED_PREFIXES) and not self.path.startswith("/appvars")
                     and path not in (ITEMS_TXT, ATTACKS_TXT))
        if cacheable:
            self.send_header("Cache-Control", "public, max-age=604800, immutable")
        elif self.command == "GET" and path.startswith(REVALIDATE_PREFIXES):
            self.send_header("Cache-Control", "no-cache")
        else:
            self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def log_message(self, fmt, *args):
        msg = fmt % args
        if " 404 " in msg or '" 404' in msg:
            log("MISSING FILE " + msg)

    def do_GET(self):
        if self.path.startswith("/crossdomain.xml"):
            body = (b'<?xml version="1.0"?><cross-domain-policy>'
                    b'<allow-access-from domain="*"/></cross-domain-policy>')
            return self._send(200, body, "text/xml")
        if self.path.startswith("/appvars"):
            reload_if_changed()
            return self._send(200, json.dumps(handlers.app_vars()).encode(), "application/json")
        if urllib.parse.urlsplit(self.path).path == ITEMS_TXT:  # spin odds and counters are filled in live
            reload_if_changed()
            with GSI_LOCK:
                body = handlers.items_txt()
            return self._send(200, body.encode("utf-8"), "text/plain; charset=utf-8")
        if urllib.parse.urlsplit(self.path).path == ATTACKS_TXT:  # moves without text crash the battle screen
            reload_if_changed()
            return self._send(200, sys.modules["movetext"].attacks_txt().encode("utf-8"), "text/plain; charset=utf-8")
        return super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8", "replace")
        path = urllib.parse.urlsplit(self.path).path
        if path.endswith("/chat/gsi/index.php") or path.endswith("/chat/gsi/gateway.php"):
            return self._gsi(raw)
        if path.startswith("/clientlog"):
            log("CLIENT " + raw[:2000])
            return self._send(200, b"ok", "text/plain")
        log(f"UNHANDLED POST {self.path} {raw[:300]}")
        return self._send(200, b"", "text/plain")

    def _gsi(self, raw):
        reload_if_changed()
        form = urllib.parse.parse_qs(raw, keep_blank_values=True)
        m = form.get("m", ["[]"])[0]
        try:
            calls = json.loads(m)
        except Exception:
            log(f"BAD GSI PAYLOAD {m[:300]}")
            return self._send(200, b"[]", "application/json")
        results = []
        for call in calls:
            method, args = int(call[0]), (call[1] if len(call) > 1 and call[1] else [])
            try:
                with GSI_LOCK:  # one request at a time: they all read and write save.json
                    ok, data = handlers.dispatch(method, args)
            except Exception:
                log(f"ERROR in {method} {args}\n{traceback.format_exc()}")
                ok, data = False, {"error": "server exception"}
            log(f"GSI {method} {json.dumps(args)[:300]} -> {'ok' if ok else 'FAIL'} {json.dumps(data)[:(20000 if method in (6802, 6810) else 200)]}")
            results.append([method, ok, data])
        body = json.dumps(results, separators=(",", ":"))
        # The client runs unescape() over the reply; protect literal percent signs.
        body = body.replace("%", "%25")
        return self._send(200, body.encode("utf-8"), "application/json")

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    if not os.path.isfile(os.path.join(GAME_DIR, "Main.swf")):
        sys.exit(f"Cannot find Main.swf in {GAME_DIR}")
    log(f"Monster Galaxy local server on http://localhost:{PORT}/play.html")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
