"""World layout built from the original map files (assets/world/maps/map_0N.swf).

Nodes and paths come from the maps' node_<id> / path_<a>_<b> symbols, so the
graph is real. Location names and wild Moga lists come from the fan wiki
(data/locations.json, built by wiki/build_data.py); ids follow the wiki's list order,
checked against the client (26 = cave entrance, 128 = citadel entrance).
Levels (except a few the wiki gives) and unlock rules are GUESSES.
"""
import json
import os
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "data", "world_graph.json"), encoding="utf-8") as f:
    GRAPH = {int(z): v for z, v in json.load(f).items()}
with open(os.path.join(HERE, "data", "locations.json"), encoding="utf-8") as f:
    LOCATIONS = {int(k): v for k, v in json.load(f).items()}

HOME = 0
# Links between zones and from home, not drawn on the maps. Client: 26 = cave gate, 128 = citadel gate;
# Pueblonia opens after Lombard's Rafting Inc. (90, at the end of the river); its Cat Taxi stop is 96.
EXTRA_LINKS = [(0, 2), (90, 96), (26, 220), (128, 190)]
# Zone entrances on both sides. Clicking one moves you straight into the other map (the client skips the
# battle there), so they count as cleared once you've walked through, i.e. both ends visited (gamedata.user_data).
# Otherwise the next stop stays locked. (A taxi ride to one end alone doesn't count.)
GATE_PAIRS = {26: 220, 220: 26, 128: 190, 190: 128}
ZONE_NAMES = {2: "Sunshire", 4: "Pueblonia", 6: "Citadel of Prophecy", 8: "Spiral Cave"}
ZONE_LEVELS = {2: (1, 16), 4: (16, 35), 6: (30, 35), 8: (6, 14)}
# Zone entry points (taxi stops). GUESS: the lowest node id in each map.
ZONE_HOME = {2: 0, 4: 96, 6: 190, 8: 220}


def _build():
    zone_of = {}
    nbrs = {}
    for z, g in GRAPH.items():
        for n in g["nodes"]:
            zone_of[n] = z
            nbrs.setdefault(n, set())
        for a, b in g["paths"]:
            nbrs.setdefault(a, set()).add(b)
            nbrs.setdefault(b, set()).add(a)
    for a, b in EXTRA_LINKS:
        if a in zone_of and b in zone_of:
            nbrs[a].add(b)
            nbrs[b].add(a)
    # Distance from home decides difficulty and unlock order.
    depth = {HOME: 0}
    parent = {}
    q = deque([HOME])
    while q:
        n = q.popleft()
        for m in sorted(nbrs[n]):
            if m not in depth:
                depth[m] = depth[n] + 1
                parent[m] = n
                q.append(m)
    return zone_of, nbrs, depth, parent


ZONE_OF, NEIGHBOURS, DEPTH, PARENT = _build()
CLIENT_CONFIGURED = set(range(2, 270, 2))  # ids present in data/locations.txt


def target_level(loc):
    if loc == HOME:
        return 0
    if LOCATIONS.get(loc, {}).get("level"):
        return LOCATIONS[loc]["level"]
    # Scale distance-from-home into each zone's level range (wiki: Sunshire 1-20 with bosses
    # around 13-16, Pueblonia up to 35). The exact curve is a GUESS.
    z = ZONE_OF.get(loc)
    lo, hi = ZONE_LEVELS[z]
    ds = [DEPTH[n] for n in GRAPH[z]["nodes"] if n in DEPTH and n != HOME]
    d0, d1 = min(ds), max(ds)
    return round(lo + (hi - lo) * (DEPTH.get(loc, d0) - d0) / max(1, d1 - d0))


def location_name(loc):
    if loc in LOCATIONS:
        return LOCATIONS[loc]["name"]
    z = ZONE_OF[loc]
    idx = GRAPH[z]["nodes"].index(loc)
    return f"{ZONE_NAMES[z]} - Stop {idx}"


# Background picture per stop (map preview images/location_thumb/<id>_BG.jpg and battle scene
# assets/locations/<id>BG/MG/FG.swf). Sunshire's pictures are shared THEMES, not one per stop, and the
# original stop -> theme table is lost, so this is matched BY HAND from stop names to the pictures (GUESS).
# Themes: 0 home, 2/45 town road, 3 field, 4 mushroom trail, 5/47 market, 6 dock, 7 castle ruins,
# 8 blue forest, 9 cemetery, 10 jungle, 11 hills, 12 palm beach, 13 coast, 14/48 swirly hill road,
# 15 forest, 16 meadow + castle, 17 castle town, 18/54 beach, 19 lighthouse, 20 mangroves, 21 dark woods,
# 22 shrine steps, 23 shore with boats, 24 sand vortex, 42/43 rapids, 44 rafting dock, 46 dark clearing,
# 49 cemetery gate, 50 garden path, 51 flower trees, 52 coastal trees, 53 beach walk, 55 purple forest,
# 56/57 flower fields, 58 forest wall, 59 river field.
# Other zones have a picture under each stop's own number; those are kept.
# Checked by eye with /bgstack.html (all three battle layers next to the preview): every number's battle scene
# matches its preview EXCEPT 2 (battle: misty plain / preview: village), 5 (beach lagoon / town shops) and
# 14 (rocky savanna / spiral road), so those three are never used.
# Pinned by quest-giver story scenes (the story picture uses the same number as the stop's background):
# Lyle at East Summer Road = 3, Sgt. Pierce at Darkwood Vault = 15, Nova at Shadowmire Edge = 46, Mia at the
# Lighthouse = 19, Sheepguy at Northside = 11, Poe = 9 (cemetery), Frederic at Cydonia = 7, Leonard at the Gates = 17,
# Lombard's Rafting = 44. The rest are matched by name and music (GUESS).
# Names sit on nodes in the wiki walking order (see wiki/build_data.py SUNSHIRE_WALK); pictures follow names.
# Sunshire pictures from monstergalaxy.cc's region page (wiki/mgcc/backgrounds.json). It agrees with 8 of the
# 9 quest-giver story scenes and with Pueblonia/Citadel/Cave using their own numbers.
BACKGROUND = {
    0: 0, 2: 45, 4: 3, 6: 13, 8: 46, 10: 47, 12: 4, 14: 24, 16: 55, 18: 15, 20: 10, 22: 58,
    24: 15, 26: 8, 28: 48, 30: 11, 32: 59, 34: 12, 36: 20, 38: 18, 40: 19, 42: 52, 44: 23, 46: 23,
    48: 51, 50: 53, 52: 18, 54: 54, 56: 50, 58: 49, 60: 9, 62: 21, 64: 21, 66: 7, 68: 22, 70: 17,
    72: 56, 74: 57, 76: 16, 78: 17, 80: 17, 82: 17, 84: 6, 86: 42, 88: 43, 90: 44, 94: 17,
}


def background_id(n):
    return BACKGROUND.get(n, n)


def world_data():
    zones = {}
    for z, g in GRAPH.items():
        locs = {}
        for n in g["nodes"]:
            if n not in DEPTH:
                continue  # unreachable on the map
            entry = {
                "name": location_name(n),
                "background_id": background_id(n),
                "target_level": target_level(n),
                "navigation_bundle": {str(m): 1 for m in sorted(NEIGHBOURS[n])},
            }
            par = PARENT.get(n)
            if par is not None and par != HOME and n in CLIENT_CONFIGURED:
                entry["restrictions_bundle"] = {"b": [par], "l": [], "q": []}
            locs[str(n)] = entry
        zones[str(z)] = {
            "name": ZONE_NAMES[z],
            "description": "",
            "required_level": 0,
            "home_location_id": ZONE_HOME[z],
            "locations": locs,
        }
    return {"world": {"2": {"name": "Moga Galaxy", "description": "",
                            "required_level": 0, "zones": zones}}}
