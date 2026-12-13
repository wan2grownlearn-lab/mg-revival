"""Quests -> server/data/quests.json.

Quest ids, names and descriptions come from the client (data/en/quests.xml).
Requirements ("Needed to Complete Quest") and rewards come from the Monster Galaxy
Database blog where it has a post for the quest. The quest type and goals are read
from that text: capture / defeat N / battle at a location / visit a location.
"""
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "monster galaxy complete assets", "completo", "data")
OUT = os.path.join(ROOT, "server", "data")

P = json.load(open(os.path.join(HERE, "posts.json"), encoding="utf-8"))
LOC = {int(k): v for k, v in json.load(open(os.path.join(OUT, "locations.json"), encoding="utf-8")).items()}
GRAPH = json.load(open(os.path.join(OUT, "world_graph.json"), encoding="utf-8"))
ZONE_OF = {n: int(z) for z, g in GRAPH.items() for n in g["nodes"]}

ITEMS = {"starseed": 6, "blueco ffee".replace(" ", ""): 4, "whistle": 2, "bonusattack": 2}
HUNT, ITEM, VISIT, CAPTURE, BATTLE = 1, 2, 3, 4, 5


def key(s):
    return re.sub(r"[^a-z]", "", s.lower())


xml = open(os.path.join(DATA, "en", "monsters.xml"), encoding="utf-8-sig").read()
MOGA = {}
for tag in re.findall(r"<monster [^>]*>", xml):  # attributes come in either order
    mid, name = re.search(r'\bid="(\d+)"', tag), re.search(r'\bname="([^"]+)"', tag)
    if mid and name:
        MOGA.setdefault(key(name.group(1)), int(mid.group(1)))

LOC_BY_NAME = {key(v["name"]): k for k, v in LOC.items() if k}
LOC_BY_NAME.update({key(a): LOC_BY_NAME[key(b)] for a, b in [
    ("town square", "Windhym Town Square"), ("the town square", "Windhym Town Square"),
    ("Lombard's", "Lombard's Rafting Inc."), ("Lombards Rafting", "Lombard's Rafting Inc."),
    ("Otto's House", "Otto's House"), ("Electrotter Sound", "Electrotter Sound"),
    ("Gertrude House", "Gertrude's House"), ("Heavenly Greens Gates", "Heavenly Greens Gate"),
    ("Lombards Rafting Inc", "Lombard's Rafting Inc."), ("Ahabs Abyss", "Ahab's Abyss"),
    ("the bridge", "Southshire Bridge"), ("Gertrude", "Gertrude's House"), ("Windhym", "Windhym Roadway"),
    ("Royal Battledome", "Royal Battledome"), ("Spiral Cave", "Spiral Cave")] if key(b) in LOC_BY_NAME})


def find_locations(text):
    """Location ids named in the text, in the order they appear."""
    t = key(text)
    hits = []
    for name, lid in LOC_BY_NAME.items():
        if len(name) >= 6:
            i = t.find(name)
            if i >= 0:
                hits.append((i, -len(name), lid))
    out = []
    for _, _, lid in sorted(hits):
        if lid not in out:
            out.append(lid)
    return out


def find_moga(text):
    """(moga id, count) pairs named in the text, plural forms included."""
    out = []
    for m in re.finditer(r"(?:(\d+)\s+)?([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)", text):
        word = key(m.group(2))
        for cand in (word, word[:-1], word[:-2]):
            if cand in MOGA and len(cand) > 2:
                pair = (MOGA[cand], int(m.group(1) or 1))
                if pair[0] not in [p[0] for p in out]:
                    out.append(pair)
                break
    return out


def classify(name, text):
    t = name + ". " + text
    low = t.lower()
    locs = find_locations(t)
    moga = find_moga(t)
    if re.search(r"\b(capture|tame|catch)\b", low) and moga:
        return CAPTURE, {str(moga[0][0]): 1}
    if re.search(r"\b(kill|defeat|beat|fight)\b", low) and moga and (re.search(r"\b(kill|defeat|beat)\s+\d+", low) or not re.search(r"defeat (him|her|the [a-z]+ there)|tamer|guard|sultan", low)):
        return HUNT, {str(m): n for m, n in moga[:2]}
    if re.search(r"\b(defeat|beat|fight|prove|test)\b", low) and locs:
        lid = locs[0]
        return BATTLE, {str(ZONE_OF[lid]): [lid]}
    if moga and re.search(r"\b(find|collect|get)\s+\d+", low):
        return HUNT, {str(moga[0][0]): int(re.search(r"\b(?:find|collect|get)\s+(\d+)", low).group(1))}
    if moga and re.search(r"defeating|fight", low):
        return HUNT, {str(moga[0][0]): 1}
    if locs:
        lid = locs[-1] if re.search(r"\b(go|head|meet|look|ride|deliver|take|listen|find)\b", low) and len(locs) > 1 and "between" not in low else locs[0]
        return VISIT, {str(ZONE_OF[lid]): [lid]}
    return None, None


def parse_reward(s):
    items = {}
    for part in re.split(r",", s):
        m = re.search(r"(\d+)", part)
        n = int(m.group(1)) if m else 1
        k = key(re.sub(r"\d+\s*x|x\s*\d+|\d+", "", part))
        for name, iid in ITEMS.items():
            if k.startswith(name) or name.startswith(k) and k:
                items[str(iid)] = items.get(str(iid), 0) + n
    return items


x = open(os.path.join(DATA, "en", "quests.xml"), encoding="utf-8-sig").read()
client = re.findall(r'<quest id="(\d+)">\s*<name>(.*?)</name>\s*<description>(.*?)</description>', x, re.S)

blog = {}
for p in P:
    if "Quests" not in p["labels"]:
        continue
    t = re.sub(r"\(.*?\)", "", p["title"]).strip()
    blog[key(t)] = p

# Story quests whose text names no place. Locations are GUESSES from the story text.
MANUAL = {
    "30": (VISIT, "West Summer Road"),      # Find Nova: "outside of town, head down the road"
    "6": (VISIT, "Oakford Shade"),          # Forest Run: "Meet Nova at the east side of the forest"
    "26": (BATTLE, "Daydusk"),              # Defeat Sheepguy (his photos quest is at Daydusk)
    "28": (BATTLE, "Gates of Windhym"),     # Defeat Leonard: tests tamers that wish to pass
}

quests, untyped = {}, []
for qid, name, desc in client:
    name, desc = html.unescape(name).strip(), html.unescape(desc).replace("\\n", " ").strip()
    desc_main = re.split(r"\s{2,}|\. \s", desc)[0]
    b = blog.get(key(name))
    needed = ""
    reward = {}
    if b:
        m = re.search(r"^Needed? to Complete Quest\s*:\s*(.+)$", b["text"], re.M)
        needed = m.group(1).strip() if m else ""
        m = re.search(r"^Reward\s*:\s*(.+)$", b["text"], re.M)
        if m:
            reward = parse_reward(m.group(1))
    qtype, goals = classify(name, needed + " " + desc_main)
    if qid in MANUAL:
        qtype, lname = MANUAL[qid]
        lid = LOC_BY_NAME[key(lname)]
        goals = {str(ZONE_OF[lid]): [lid]}
    if qtype is None:
        untyped.append((int(qid), name))
        continue
    locs = find_locations(name + " " + needed + " " + desc)
    e = {"name": name, "type": qtype, "goals": goals, "locations": locs,
         "reward": {"i": reward} if reward else {}, "blog": bool(b)}
    if b:
        e["source"] = b["url"]
    quests[qid] = e

# Overlay from monstergalaxy.cc (wiki/fetch_mgcc.py): per-quest type, goal, places and rewards, for quests
# the client has. Its item rewards agree with the blog wherever both exist, and it adds the Moga Cash ("c").
# Collect-item quests keep our stand-in (defeat the Moga that drops it): the client has no ids for quest items.
MGCC = os.path.join(ROOT, "wiki", "mgcc", "quests.json")
SITE_ITEMS = {"Starseed": "6", "Blue Coffee": "4", "Whistle": "2", "Evolution Potion": "1576"}
site_fixed = []
if os.path.exists(MGCC):
    client_ids = {qid for qid, _, _ in client}
    names = {qid: html.unescape(n).strip() for qid, n, _ in client}
    for sq in json.load(open(MGCC, encoding="utf-8")):
        qid = str(sq["id"])
        if qid not in client_ids:
            continue
        step = (sq.get("steps") or [""])[0]
        places = [LOC_BY_NAME.get(key(p)) for p in sq.get("places", [])]
        places = [x for x in places if x is not None]
        mogas = [MOGA.get(key(m.replace("-", " "))) for m in sq.get("mogas", [])]
        mogas = [m for m in mogas if m]
        n = re.match(r"(?:Defeat|Capture|Win) (\d+)", step)
        n = int(n.group(1)) if n else 1
        qtype = goals = None
        if step.startswith(("Travel to", "Go to")) and places:
            qtype, goals = VISIT, {str(ZONE_OF[places[0]]): [places[0]]}
        elif step.startswith(("Beat the team", "Beat a team", "Win")) and places:
            qtype, goals = BATTLE, {}
            for pl in places:
                goals.setdefault(str(ZONE_OF[pl]), []).append(pl)
        elif step.startswith("Capture") and mogas:
            qtype, goals = CAPTURE, {str(m): 1 for m in mogas}
        elif step.startswith("Defeat") and mogas:
            qtype, goals = HUNT, {str(m): n for m in mogas}
        reward = {}
        for item, qty in sq.get("reward", []):
            if item == "Moga Cash":
                reward["c"] = qty
            elif item in SITE_ITEMS:
                reward.setdefault("i", {})[SITE_ITEMS[item]] = qty
        if sq.get("places") and not places:
            # Every stop it names is missing from our map files (e.g. Blackglow in the late Spiral Cave).
            if qid in quests:
                quests[qid]["missing_stop"] = sq["places"]
            continue
        e = quests.get(qid) or {"name": names[qid], "type": None, "goals": {}, "locations": [], "reward": {}, "blog": False}
        if qtype:
            e["type"], e["goals"] = qtype, goals
        if e["type"] is None:
            continue
        if places:
            e["locations"] = places
        if reward:
            e["reward"] = reward
        e["mgcc"] = f"https://monstergalaxy.cc/wiki/quests/{qid}"
        quests[qid] = e
        site_fixed.append(qid)
    untyped = [(i, n) for i, n in untyped if str(i) not in quests]
print("checked against monstergalaxy.cc:", len(site_fixed))

json.dump(quests, open(os.path.join(OUT, "quests.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
from collections import Counter
print("quests:", len(quests), "of", len(client), "| from blog:", sum(1 for q in quests.values() if q["blog"]),
      "| with rewards:", sum(1 for q in quests.values() if q["reward"]))
print("types:", Counter(q["type"] for q in quests.values()))
print("no type:", len(untyped), untyped[:15])
