"""Turn the downloaded wiki pages into server data files.

Outputs (server/data/):
  species.json   monster id -> zodiac, rarity, archetype, stars, starter flag (from Moga infoboxes)
  locations.json location id -> name, Moga ids found there (from "Mogas by Location" + "Pueblonia")
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "server", "data")
MONSTERS_XML = os.path.join(ROOT, "monster galaxy complete assets", "completo", "data", "en", "monsters.xml")

P = json.load(open(os.path.join(HERE, "pages.json"), encoding="utf-8"))

ZODIAC = {"aries": 2, "taurus": 4, "gemini": 6, "cancer": 8, "leo": 10, "virgo": 12, "libra": 14,
          "scorpio": 16, "sagittarius": 18, "capricorn": 20, "aquarius": 22, "pisces": 24}
RARITY = {"training": 0, "beginner": 1, "common": 2, "uncommon": 3, "rare": 4, "super rare": 5,
          "super-rare": 5, "superrare": 5, "epic": 6, "legendary": 7, "galactic": 8}
CLASS = {"striker": 1, "tank": 2, "balanced": 3, "balance": 3}

# --- client names -> ids
xml = open(MONSTERS_XML, encoding="utf-8-sig").read()
NAME_TO_ID = {}
for mid, name in re.findall(r'<monster id="(\d+)" name="([^"]+)"', xml):
    NAME_TO_ID.setdefault(re.sub(r"[^a-z]", "", name.lower()), int(mid))
ALIASES = {"munninn": "munnin", "plasmian": "plasmians", "yugere": "yugure", "boogoleef": "boogaleef",
           "zepplelin": "zeppelin", "rourstache": "roarstache", "peepee": "peepee", "buger": "burger",
           "lcevia": "icevia", "pluskop": "pluksop", "humanatee": "humanatee", "cathlulu": "cathulu"}


def moga_id(name):
    key = re.sub(r"\(.*?\)", "", name)
    key = re.sub(r"lv\.?\s*\d+|lvl\s*\d+", "", key, flags=re.I)
    key = re.sub(r"[^a-z]", "", key.lower())
    key = ALIASES.get(key, key)
    if key in NAME_TO_ID:
        return NAME_TO_ID[key]
    if key.endswith("s") and key[:-1] in NAME_TO_ID:
        return NAME_TO_ID[key[:-1]]
    return None


def field(text, name):
    m = re.search(r"\|\s*%s\s*=\s*([^|}\n]*)" % name, text, re.I)
    return m.group(1).strip() if m else ""


def stars(text, name):
    m = re.search(r"\|\s*%s\s*=\s*((?:\[\[File:Star\.png\]\]\s*)+)" % name, text, re.I)
    return m.group(1).count("Star.png") if m else None


# --- species from Moga infoboxes
species, unmatched = {}, []
for title, page in P.items():
    text, cats = page["text"], [c.lower() for c in page["categories"]]
    has_box = re.search(r"\{\{\s*(Template:)?Moga\b", text)
    if not has_box and "moga" not in cats and not any(c in ZODIAC for c in cats):
        continue
    if "character" in " ".join(cats):
        continue
    # "Basic" sections: *'''Zodiac''': Aries / *'''Rarity:''' Uncommon
    for key in ("Zodiac", "Rarity", "Class"):
        m = re.search(r"'''\s*%s\s*:?\s*'''\s*:?\s*\[*([A-Za-z -]+)" % key, text)
        if m and not field(text, key):
            text += "\n|%s = %s\n" % (key, m.group(1).strip())
    mid = moga_id(title)
    if mid is None:
        unmatched.append(title)
        continue
    z = ZODIAC.get(field(text, "Zodiac").lower().strip(" []"))
    if z is None:
        z = next((ZODIAC[c] for c in cats if c in ZODIAC), None)
    r = RARITY.get(field(text, "Rarity").lower().strip(" []"))
    if r is None:
        r = next((RARITY[c.replace(" moga", "")] for c in cats if c.replace(" moga", "") in RARITY), None)
    cl = CLASS.get(field(text, "Class").lower().strip(" []"))
    if cl is None:
        cl = next((CLASS[c.split()[0]] for c in cats if c.endswith("mogas") and c.split()[0] in CLASS), None)
    entry = {"name": title, "zodiac": z, "rarity": r, "archetype": cl,
             "attack_stars": stars(text, "Attack"), "defense_stars": stars(text, "Defense"),
             "starter": "starter" in cats}
    species[str(mid)] = {k: v for k, v in entry.items() if v is not None}

# --- locations
def clean(t):
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", "", t)
    return t.replace("'''", "").replace("''", "")


mbl = clean(P["Mogas by Location"]["text"])
encounters = {}
levels = {}
for line in mbl.splitlines():
    m = re.match(r"\s*([A-Z][A-Za-z' .]+?)\s*(?:\(lv\.? ?\d+\))?\s*(?:[:\-–]|lv ?\d+-)\s*(.+)", line)
    if not m or line.startswith(("Note", "READ", "NB", "Special")):
        continue
    place, rest = m.group(1).strip(), m.group(2)
    ids = []
    for part in re.split(r"[,\[\]]", rest):
        mid = moga_id(part)
        if mid and mid not in ids:
            ids.append(mid)
    if ids:
        encounters[re.sub(r"[^a-z]", "", place.lower())] = ids
        lv = re.search(r"lv(?:l|\.)?\s*(\d+)", line, re.I)
        if lv:
            levels[re.sub(r"[^a-z]", "", place.lower())] = int(lv.group(1))

SUNSHIRE = ["West Summer Road", "East Summer Road", "Warmwood Trail", "Summer Field", "Shadowmire Edge",
            "Miasma Depths", "Mega Hole", "Shadowmire Bulwark", "Darkwood", "Mourningwood Pass",
            "Oakford Shade", "Darkwood Vault", "Spiral Cave"]
# Remaining Sunshire names in the order the wiki lists them (that order matches location ids).
sun_section = mbl[mbl.index("SUNSHIRE"):mbl.index("PUEBLONIA")]
for line in sun_section.splitlines():
    m = re.match(r"\s*([A-Z][A-Za-z' .]+?)\s*:", line)
    if m:
        n = m.group(1).strip()
        if n not in SUNSHIRE and not n.startswith(("Note", "READ", "Special", "East")):
            SUNSHIRE.append(n)

PUEBLONIA = [l.strip("* []").split("|")[-1].replace("&nbsp;", " ").strip()
             for l in clean(P["Pueblonia"]["text"]).splitlines() if l.startswith("*")]
# Anchor: WorldModel.TOWER_ENTRANCE = 128, which is "Citadel Entrance". The first node (96) is the
# zone's Cat Taxi stop (client quest 22: "take a Cat Taxi to Pueblonia"; monstergalaxy.cc lists it first).
PUEBLONIA.insert(0, "Cat Taxi")
for extra in ["Rankwallow", "Greensteps", "Lapis Forest", "Adventure Island", "Lazuli Grove", "Cerulean Pond",
              "Old Dusty Trail", "Mussel Shoals", "Jade Copse", "Green Mile", "Cortex Shell"]:
    PUEBLONIA.append(extra)

# Tower floors in order (monstergalaxy.cc, matching the client's Oracle quests 290-314).
CITADEL = ["Citadel Entrance", "Zodiac Rodeo", "Orion's Chalice", "Eye of Hades", "The Murderhorn",
           "Boruff's Unpleasantry", "The Atahualpa Strangler", "Corpsemaker Supreme", "Daemon's Dojo",
           "The Terrordome"]
# Cave nodes 220-230 (map_04): the way back to Sunshire, then the first cave stops (monstergalaxy.cc order).
CAVE = ["Sunshire", "Lightsfall", "Daydusk", "Mushroom Alley 1", "Mushroom Alley 2", "Lightless Bend 1"]


# Spelling fixes for names as the wiki's Pueblonia list writes them (Mogas by Location spells them right).
FIX = {"Titans Staricase": "Titan's Staircase", "Electrotter sound": "Electrotter Sound",
       "Portal o Ruins": "Portal o' Ruins", "Ottos House": "Otto's House", "Sinalta Plaza": "Sitnalta Plaza",
       "Sinalta Field": "Sitnalta Field", "Sandshard City": "Sandshard Islet", "Rogues Rendezvous": "Rogues Rendezvous",
       "Princes Perch": "Prince's Perch", "DungenessDock": "Dungeness Dock",
       "Wiindhym Flowerpit": "Windhym Flowerpit", "Wyndhym Town Square": "Windhym Town Square",
       "Gentrudes House": "Gertrude's House", "MadBeetch River": "Madbeetch River",
       "MadBeetch Rapids": "Madbeetch Rapids", "Lombards Rafting Inc": "Lombard's Rafting Inc."}


def assign(names, ids):
    out = {}
    for name, lid in zip(names, ids):
        k = re.sub(r"[^a-z]", "", {"The Murderhorn": "Murderhorn",
                                   "Boruff's Unpleasantry": "Borruff's Unpleasantry"}.get(name, name).lower())
        enc = encounters.get(k) or encounters.get(re.sub(r"[^a-z]", "", re.sub(r"\s*\d+$", "", name).lower()), [])
        out[str(lid)] = {"name": FIX.get(name, name), "moga": enc}
        lv = levels.get(re.sub(r"[^a-z]", "", name.lower()))
        if lv:
            out[str(lid)]["level"] = lv
    return out


locations = {"0": {"name": "Home", "moga": []}}
GRAPH = json.load(open(os.path.join(OUT, "world_graph.json"), encoding="utf-8"))  # real map node ids
# The wiki lists Sunshire stops in walking order along the map's paths (depth first), not id order:
# 6 -> 10 -> 8, and after Spiral Cave (26) the beach branch 34..40, the dock 42..46, the peninsula
# 48..54, then back up 28..32 to Heavenly Greens (56). Checked against map_01.swf art: 14 is the sand
# swirl (Mega Hole), 26 the cave hole, 36 the mangroves, 40 the lighthouse, 46 the pier, 66 the castle.
SUNSHIRE_WALK = [2, 4, 6, 10, 8, 12, 14, 16, 18, 20, 22, 24, 26, 34, 36, 38, 40, 42, 44, 46, 48, 50, 52, 54,
                 28, 30, 32] + list(range(56, 82, 2)) + [94, 82, 84, 86, 88, 90]
# (80 Town Square -> 94 Gertrude's House inside town, then 82 Southshire ... 90 Lombard's Rafting at the river)
assert sorted(SUNSHIRE_WALK) == sorted(n for n in GRAPH["2"]["nodes"] if n)
locations.update(assign(SUNSHIRE, SUNSHIRE_WALK))
locations.update(assign(PUEBLONIA, GRAPH["4"]["nodes"]))
locations.update(assign(CITADEL, GRAPH["6"]["nodes"]))
locations.update(assign(CAVE, GRAPH["8"]["nodes"]))

# Stop levels from monstergalaxy.cc (wiki/fetch_mgcc.py), matched by zone order. That site is a fan rework;
# its levels are the best list available (the originals were never published), so they replace our guesses.
_mgcc = os.path.join(HERE, "mgcc", "regions.json")
if os.path.exists(_mgcc):
    _R = json.load(open(_mgcc, encoding="utf-8"))
    for z, slug in (("2", "sunshire"), ("4", "pueblonia"), ("6", "tower-citadel"), ("8", "spiral-cave")):
        ids = sorted(GRAPH[z]["nodes"])
        for lid, row in zip(ids, _R[slug]):
            if row.get("level"):
                locations[str(lid)]["level"] = row["level"]
            # Empty Moga list: take the site's, keeping only Moga that exist in the client.
            if not locations[str(lid)]["moga"] and row.get("kind") == "Wild":
                locations[str(lid)]["moga"] = [m for m in (moga_id(x.replace("-", " ")) for x in row["mogas"]) if m]
            def norm(n):
                return re.sub(r"[^a-z0-9]", "", n.lower())
            if norm(row["name"]) != norm(locations[str(lid)]["name"]) and lid != 220:
                print("name differs from monstergalaxy.cc:", lid, locations[str(lid)]["name"], "/", row["name"])

os.makedirs(OUT, exist_ok=True)
json.dump(species, open(os.path.join(OUT, "species.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
json.dump(locations, open(os.path.join(OUT, "locations.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

print("species:", len(species), "unmatched wiki pages:", unmatched)
print("starters:", sorted((v["zodiac"], v["name"]) for v in species.values() if v.get("starter") and "zodiac" in v))
print("sunshire names:", len(SUNSHIRE), "pueblonia names:", len(PUEBLONIA))
print("locations with Moga lists:", sum(1 for v in locations.values() if v["moga"]))
