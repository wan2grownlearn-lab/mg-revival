"""Team screen series per Moga -> server/data/series.json.

The Team (Mogadex) screen has five series buttons (assets/dex/tokens.swf): 0 Basic, 1 Advanced,
2 Premium and Event, 3 Evolution, 4 "Series 5". The client puts each Moga on one by the `position`
field of the Dex reply. The client data has no series, so it is rebuilt from, in order of trust:
  1. the fan wiki's "Mogas List" and zodiac pages, which list Moga under those same headings;
  2. Moga pages tagged "Evolution Mogas" / "Premium and event", and evolution results (data/evolutions.json);
  3. Moga that event quests ask for (monstergalaxy.cc, wiki/mgcc/quests.json) -> Premium and Event;
  4. starters -> Basic;
  5. GUESS for the rest: Moga that live in Sunshire -> Basic, elsewhere -> Advanced (right 64% of the time
     on Moga the wiki does place), not found in any wild list -> Premium and Event.
Run: py -I wiki/build_series.py
"""
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "server", "data")
DATA = os.path.join(ROOT, "monster galaxy complete assets", "completo", "data")

BASIC, ADVANCED, PREMIUM, EVOLUTION, SERIES5 = 0, 1, 2, 3, 4
SECTIONS = {"basic": BASIC, "basicmogas": BASIC, "advanced": ADVANCED, "advancedmogas": ADVANCED,
            "premiumandevent": PREMIUM, "evolution": EVOLUTION, "zodiacislands": SERIES5,
            "zodiacislandsexclusives": SERIES5, "dragonsexile": SERIES5}
ZODIAC_PAGES = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius",
                "Capricorn", "Aquarius", "Pisces"]


def key(s):
    return re.sub(r"[^a-z]", "", s.lower())


xml = open(os.path.join(DATA, "en", "monsters.xml"), encoding="utf-8-sig").read()
ID = {}
for tag in re.findall(r"<monster [^>]*>", xml):
    i, n = re.search(r'\bid="(\d+)"', tag), re.search(r'\bname="([^"]+)"', tag)
    if i and n:
        ID.setdefault(key(n.group(1)), int(i.group(1)))
ALL = sorted(set(ID.values()))

series, source = {}, {}


def put(mid, s, why):
    if mid and mid not in series:
        series[mid], source[mid] = s, why


P = json.load(open(os.path.join(HERE, "pages.json"), encoding="utf-8"))
# 1. list pages
for page in ["Mogas List"] + ZODIAC_PAGES:
    if page not in P:
        continue
    parts = re.split(r'==+\s*"?([^=\n]+?)"?\s*==+', P[page]["text"])
    for head, body in zip(parts[1::2], parts[2::2]):
        s = SECTIONS.get(key(head))
        if s is None:
            continue
        for name in re.findall(r"\[\[([^\]|#]+)", body):
            put(ID.get(key(re.sub(r"\(.*?\)", "", name))), s, "wiki list")
# 2. page categories and evolution results
for title, p in P.items():
    mid = ID.get(key(re.sub(r"\(.*?\)", "", title)))
    cats = {key(c) for c in re.findall(r"\[\[Category:([^\]]+)\]\]", p["text"])}
    if "evolutionmogas" in cats:
        put(mid, EVOLUTION, "wiki page")
    elif cats & {"premiumandevent", "premiumandevents"}:
        put(mid, PREMIUM, "wiki page")
for r in json.load(open(os.path.join(OUT, "evolutions.json"))).values():
    put(r["to"], EVOLUTION, "evolution result")
# 3. event quest Moga
mgcc = os.path.join(HERE, "mgcc", "quests.json")
if os.path.exists(mgcc):
    for q in json.load(open(mgcc, encoding="utf-8")):
        if q.get("kind") == "Event":
            for slug in q.get("mogas", []):
                put(ID.get(key(slug.replace("-", " "))), PREMIUM, "event quest")
# 4. starters
for k, v in json.load(open(os.path.join(OUT, "species.json"), encoding="utf-8")).items():
    if v.get("starter"):
        put(int(k), BASIC, "starter")
# 5. GUESS by where it lives
zones = {}
for k, v in json.load(open(os.path.join(OUT, "locations.json"), encoding="utf-8")).items():
    for m in v["moga"]:
        zones.setdefault(m, set()).add("sunshire" if int(k) < 96 else "other")
for mid in ALL:
    if mid in zones:
        put(mid, BASIC if "sunshire" in zones[mid] else ADVANCED, "GUESS by map")
    else:
        put(mid, PREMIUM, "GUESS not wild")

json.dump({"series": {str(k): v for k, v in sorted(series.items())},
           "source": {str(k): v for k, v in sorted(source.items())}},
          open(os.path.join(OUT, "series.json"), "w", encoding="utf-8"), indent=0)
print("series:", Counter(series.values()), "| sources:", Counter(source.values()))
