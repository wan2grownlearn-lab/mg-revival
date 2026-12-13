"""Start Monster Galaxy in the native Ruffle desktop player (faster than the browser version).

The game server must already be running (server/server.py on port 8000); "Play Monster Galaxy (Desktop).bat"
starts it first. Ruffle desktop is the official build from github.com/ruffle-rs/ruffle in tools/ruffle-desktop.
Extra arguments are passed to Ruffle, e.g.  py tools/play_desktop.py --quality best
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUFFLE = ROOT / "tools" / "ruffle-desktop" / "ruffle.exe"
SERVER = "http://127.0.0.1:8000"


def wait_for_server(seconds=20):
    end = time.time() + seconds
    while True:
        try:
            with urllib.request.urlopen(SERVER + "/appvars", timeout=2) as r:
                return json.load(r)
        except OSError:
            if time.time() > end:
                sys.exit("The game server is not running on port 8000. Start it with Play Monster Galaxy.bat first.")
            time.sleep(0.5)


def main():
    app_vars = wait_for_server()
    args = [
        str(RUFFLE),
        "-Pv=local",
        "-PappVars=" + json.dumps(app_vars, separators=(",", ":")),
        # The game calls the old Facebook page's JavaScript; there is none here, so answer those calls with nothing.
        "--dummy-external-interface",
        # 4x anti-aliasing: the sharpest setting that stays smooth. Try --quality best or high8x8 for even smoother edges.
        "--quality", "high",
        "--width", "1140", "--height", "990",   # 1.5x the game's 760x660 stage
        "--letterbox", "on",
        # The game asks for "no scale" (it was sized by the Facebook page); force it to fill the window instead.
        "--scale", "show-all", "--force-scale",
        "--power", "high",                      # use the dedicated graphics card
        "--storage", "disk",
        "--open-url-mode", "deny",              # the game's old Facebook links would open dead pages
        "--no-gui",
    ]
    args += sys.argv[1:]
    args.append(SERVER + "/Main.swf")
    subprocess.Popen(args, cwd=str(RUFFLE.parent))


if __name__ == "__main__":
    main()
