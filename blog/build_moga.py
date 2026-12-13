"""Moga facts from the Monster Galaxy Database blog posts -> server/data/blog_moga.json.

Per Moga id: zodiac, archetype, rarity, attack/defense (blog numbers), move names
(physical, upgraded physical, zodiac, upgraded zodiac, special, other) and locations.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "monster galaxy complete assets", "completo", "data")
OUT = os.path.join(ROOT, "server", "data")

P = json.load(open(os.path.join(HERE, "posts.json"), encoding="utf-8"))

ZODIAC = {"aries": 2, "taurus": 4, "gemini": 6, "cancer": 8, "leo": 10, "virgo": 12, "libra": 14,
          "scorpio": 16, "sagittarius": 18, "capricorn": 20, "aquarius": 22, "pisces": 24}
RARITY = {"training": 0, "beginner": 1, "common": 2, "uncommon": 3, "rare": 4, "super rare": 5,
          "super-rare": 5, "superrare": 5, "epic": 6, "legendary": 7, "limited": 8, "galactic": 8}
CLASS = {"striker": 1, "tank": 2, "balanced": 3, "balance": 3}

xml = open(os.path.join(DATA, "en", "monsters.xml"), encoding="utf-8-sig").read()
NAME_TO_ID = {}
for mid, name in re.findall(r'<monster id="(\d+)" name="([^"]+)"', xml):
    NAME_TO_ID.setdefault(re.sub(r"[^a-z]", "", name.lower()), int(mid))

ATTACK_NAMES = {}
for name in re.findall(r"^\s*TEXT\s+(.+?)\s*$", open(os.path.join(DATA, "attacks.txt"), encoding="utf-8-sig").read(), re.M):
    ATTACK_NAMES.setdefault(re.sub(r"[^a-z]", "", name.lower()), name)


ALIASES = {"munninn": "muninn", "paroot": "parroot"}


def key(s):
    return re.sub(r"[^a-z]", "", s.lower())


def attack_name(s):
    """Blog move name -> the game's own spelling, or None if the game has no such move."""
    s = re.sub(r"(?i)^(special|other|random)\s+(ability|attack)\s*:", "", s)
    s = re.split(r"\s+-\s+|-\s|\s-", s)[0]
    return ATTACK_NAMES.get(key(s))


def val(text, *labels):
    for lab in labels:
        m = re.search(r"^[ 	]*%s[ 	]*:[ 	]*(.+?)[ 	]*$" % lab, text, re.M | re.I)
        if m:
            return m.group(1).strip()
    return ""


def num(s):
    m = re.search(r"\d+(?:\.\d+)?", s or "")
    return float(m.group()) if m else None


moga, skipped = {}, []
for p in P:
    text = p["text"]
    if not re.search(r"^\s*(Sign|Zodiac)\s*:", text, re.M):
        continue
    title = re.sub(r"\(.*?\)", "", p["title"]).strip()
    mid = NAME_TO_ID.get(ALIASES.get(key(title), key(title)))
    if mid is None:
        skipped.append(p["title"])
        continue
    e = {"name": title, "source": p["url"]}
    z = ZODIAC.get(key(val(text, "Sign", "Zodiac")))
    if z:
        e["zodiac"] = z
    r = RARITY.get(val(text, "Rarity").lower().strip(" ."))
    if r is not None:
        e["rarity"] = r
    c = CLASS.get(key(val(text, "Class")))
    if c:
        e["archetype"] = c
    for f in ("Attack", "Defense"):
        n = num(val(text, f))
        if n is not None:
            e[f.lower()] = n
    loc = val(text, "Location", "Locations")
    if loc:
        loc = re.sub(r"(?i)quest in [^.]*\.|other\s*:", ",", loc)
        e["locations"] = [s.strip(" .") for s in re.split(r"[,;]", loc) if s.strip(" .")]

    # Moves: labelled form, or the older bare list after "Skills:" (physical, zodiac, special).
    labelled = {
        "physical": val(text, "Physical Attack"), "physical_up": val(text, "Upgraded Physical Attack"),
        "zodiac_move": val(text, "Z-Attack", "Zodiac Attack"), "zodiac_move_up": val(text, "Upgraded Z-Attack", "Upgraded Zodiac Attack"),
        "special": val(text, "Special Ability", "Special Attack"), "other": val(text, "Other Ability", "Random Ability"),
    }
    # Unlabelled lines in the Skills block fill the next empty slot, in the blog's order.
    m = re.search(r"^[ \t]*Skills[ \t]*:[ \t]*\n((?:.*\n?){1,8})", text, re.M)
    if m:
        bare = []
        for l in m.group(1).splitlines():
            l = l.strip()
            if not l or ":" in l:
                continue
            if re.match(r"(?i)(online|game|video)", l):
                break
            bare.append(l)
        free = [k for k in ("physical", "zodiac_move", "special", "other") if not labelled[k]]
        for slot, name in zip(free, bare):
            labelled[slot] = name
    for slot, name in labelled.items():
        if name and attack_name(name):
            e[slot] = attack_name(name)
        elif name:
            e.setdefault("unknown_moves", []).append(name)
    if mid in moga:  # keep the richer post
        if len(json.dumps(e)) <= len(json.dumps(moga[mid])):
            continue
    moga[mid] = e

json.dump({str(k): v for k, v in sorted(moga.items())}, open(os.path.join(OUT, "blog_moga.json"), "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
print("moga:", len(moga), "skipped titles:", skipped)
for f in ("zodiac", "rarity", "archetype", "attack", "physical", "physical_up", "zodiac_move", "zodiac_move_up", "special", "other", "locations"):
    print(f, sum(1 for v in moga.values() if f in v))
unk = sorted({u for v in moga.values() for u in v.get("unknown_moves", [])})
print("move names not in the game's list:", len(unk), unk[:40])
