# Builds server/data/evolutions.json: Moga evolution (fusion) recipes, from the fan wiki pages
# (wiki/pages.json) and the fan blog posts (blog/posts.json), matched to the client's monsters.xml ids.
#   {"fromId": {"to": toId, "qty": copies needed, "potions": Evolution Potions, "src": "wiki"/"blog", "qty_known": bool}}
# Run:  py -I wiki/build_evolutions.py
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "monster galaxy complete assets", "completo")

xml = open(os.path.join(GAME, "data", "en", "monsters.xml"), encoding="utf-8-sig").read()
PAIRS = []
for tag in re.findall(r"<monster [^>]*>", xml):  # attribute order varies
    i, n = re.search(r'id="(\d+)"', tag), re.search(r'name="([^"]+)"', tag)
    if i and n:
        PAIRS.append((int(i.group(1)), n.group(1)))
NAMES = {}
for i, n in PAIRS:
    NAMES.setdefault(re.sub(r"[^a-z0-9]", "", n.lower()), i)
ID2NAME = dict(PAIRS)

WORDNUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def lookup(name):
    n = norm(name)
    for cand in (n, re.sub(r"s$", "", n), re.sub(r"es$", "", n), re.sub(r"moga$", "", n)):
        if cand in NAMES:
            return NAMES[cand]
    return None


def clean(text):
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", text)          # [[A|B]] -> B
    text = re.sub(r"\[https?://\S+/wiki/\S+ ([^\]]+)\]", r"\1", text)       # [url Name] -> Name
    text = text.replace(" ", " ").replace("'''", "").replace("''", "")
    return text


NAME = r"([A-Z][A-Za-z.\-' ]{1,24}?)"
NAME_ANY = r"([A-Za-z][A-Za-z.\-' ]{1,24}?)"
recipes = {}
log = []


def add(frm, to, qty, potions, src, where):
    if frm is None or to is None or frm == to:
        return
    cur = recipes.get(frm)
    entry = {"to": to, "qty": qty or 3, "potions": potions or 1, "qty_known": bool(qty), "src": src}
    if cur and (cur["qty_known"] or not qty):
        if cur["to"] != to:
            log.append(f"conflict {ID2NAME.get(frm)}: {ID2NAME.get(cur['to'])} vs {ID2NAME.get(to)} ({where})")
        return
    recipes[frm] = entry


def scan(title, text, src):
    me = lookup(title)
    t = clean(text)
    pot = re.search(r"(\d+) [Ee]volution [Pp]otions?", t)
    potions = int(pot.group(1)) if pot else None
    # "<N> Brolos evolve to Rooney"
    for m in re.finditer(r"\b(\d) " + NAME + r"s? evolves? (?:in)?to " + NAME + r"\b", t):
        add(lookup(m.group(2)), lookup(m.group(3)), int(m.group(1)), potions, src, title)
    # "Evolves into: X", "evolves into X with the use of four X's"
    for m in re.finditer(r"[Ee]volves? (?:in)?to:? (?:a )?" + NAME_ANY + r"(?=[\s.,;!(\n]|$)([\s\S]{0,60})", t):
        q = re.search(r"(?:use of|need|needs|requires?|with) (\d|two|three|four|five|six)\b", m.group(2), re.I)
        add(me, lookup(m.group(1)), WORDNUM.get(q.group(1).lower()) if q else None, potions, src, title)
    # "Evolves from 3 Trolos", "Evolves From Ibex."
    for m in re.finditer(r"[Ee]volves? [Ff]rom:? (?:(\d|two|three|four|five) )?" + NAME + r"(?=[\s.,;!(\n]|$)", t):
        q = m.group(1)
        add(lookup(m.group(2)), me, WORDNUM.get(q.lower()) if q else None, potions, src, title)


pages = json.load(open(os.path.join(HERE, "pages.json"), encoding="utf-8"))
for title, p in pages.items():
    if "(Pok" in title:
        continue
    scan(re.sub(r" \(Moga\)$", "", title), p.get("text", ""), "wiki")
for p in json.load(open(os.path.join(ROOT, "blog", "posts.json"), encoding="utf-8")):
    scan(p.get("title", ""), p.get("text", ""), "blog")

out = {str(k): v for k, v in sorted(recipes.items())}
json.dump(out, open(os.path.join(ROOT, "server", "data", "evolutions.json"), "w", encoding="utf-8"), indent=1)
print(len(out), "recipes,", sum(v["qty_known"] for v in out.values()), "with known copy counts")
for l in log:
    print(l)
if "-v" in sys.argv:
    for k, v in out.items():
        print(f'{ID2NAME.get(int(k))} -> {ID2NAME.get(v["to"])}  x{v["qty"]}{"" if v["qty_known"] else "?"} +{v["potions"]}p [{v["src"]}]')
