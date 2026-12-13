"""Moga species data and stat formulas. All numbers here are GUESSES:
the real server tables are lost. The client's own Archetype table
(gaia/moga/monster/Archetype.as) is used for attack/defense multipliers.
"""
import hashlib

import attacks

STRIKER, TANK, BALANCE = 1, 2, 3
# Archetype.as: [rarity 0..8] -> multiplier
ATTACK = {STRIKER: [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5],
          TANK: [0.5, 0.5, 1, 1, 1.5, 2, 2.5, 3, 5],
          BALANCE: [1, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5]}
DEFENSE = {STRIKER: [0.5, 0.5, 1, 1, 1.5, 2, 2.5, 3, 5],
           TANK: [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5],
           BALANCE: [1, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5]}

SIGNS = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24]

# Species facts from the fan wiki (server/data/species.json, built by wiki/build_data.py):
# zodiac, rarity, archetype. Anything the wiki lacks gets stable pseudo-random values.
import json as _json
import os as _os

WIKI = {int(k): v for k, v in _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                                            "data", "species.json"), encoding="utf-8")).items()}

BLOG = {int(k): v for k, v in _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                                            "data", "blog_moga.json"), encoding="utf-8")).items()}

# Starters: ids 2-72 in triples, one triple per sign. Aries first, then the rest alphabetically
# (confirmed by the wiki: Aries 2/4/6, Aquarius 8/10/12, ..., Gemini 26/28/30 = Gogh/Huey/Tigon).
STARTER_ORDER = [2, 22, 8, 20, 6, 10, 14, 24, 18, 16, 4, 12]
STARTERS = {z: [2 + 6 * i, 4 + 6 * i, 6 + 6 * i] for i, z in enumerate(STARTER_ORDER)}

# Hand fixes on top of the wiki.
OVERRIDES = {}
for _z, _ids in STARTERS.items():
    for _m in _ids:
        OVERRIDES[_m] = {"zodiac": _z}


def _h(type_id, salt):
    return int(hashlib.md5(f"{type_id}:{salt}".encode()).hexdigest(), 16)


def _archetype_from_stars(w):
    a, d = w.get("attack", w.get("attack_stars")), w.get("defense", w.get("defense_stars"))
    if not a or not d:
        return None
    return STRIKER if a > d else TANK if d > a else BALANCE


def species(type_id):
    type_id = int(type_id)
    # Blog (Monster Galaxy Database, 2011) first, then the fan wiki.
    w = dict(WIKI.get(type_id, {}))
    w.update({k: v for k, v in BLOG.get(type_id, {}).items() if k in ("zodiac", "rarity", "archetype", "attack", "defense")})
    s = {
        "zodiac": w.get("zodiac") or SIGNS[_h(type_id, "z") % 12],
        "rarity": w.get("rarity") if w.get("rarity") is not None else [2, 2, 2, 3, 3, 4, 5, 6][_h(type_id, "r") % 8],
        "archetype": w.get("archetype") or _archetype_from_stars(w) or [STRIKER, TANK, BALANCE][_h(type_id, "a") % 3],
        "speed": 3 + _h(type_id, "s") % 6,
    }
    if type_id <= 72:
        s["rarity"] = 3  # wiki: starters are Uncommon
    s.update(OVERRIDES.get(type_id, {}))
    return s


def props(type_id, level=1):
    sp = species(type_id)
    a = ATTACK[sp["archetype"]][sp["rarity"]]
    d = DEFENSE[sp["archetype"]][sp["rarity"]]
    hp_mul = {STRIKER: 0.9, TANK: 1.15, BALANCE: 1.0}[sp["archetype"]]
    return {
        "hp": max_hp(type_id, level),
        "speed": sp["speed"],
        "zodiac_id": sp["zodiac"],
        "physical_attack": round(8 + level * a * 1.5),
        "physical_defense": round(8 + level * d * 1.5),
        "zodiac_attack": round(8 + level * a * 1.6),
        "zodiac_defense": round(8 + level * d * 1.6),
        "nap_time": 300,
        "rarity": sp["rarity"],
        "catch_threshold": sp["archetype"],
        "hp_mul": hp_mul,
    }


def max_hp(type_id, level):
    sp = species(type_id)
    mul = {STRIKER: 0.9, TANK: 1.15, BALANCE: 1.0}[sp["archetype"]]
    return round((30 + 7 * level) * mul)


def xp_for_level(level):
    """Total XP needed to reach `level`."""
    return 10 * (level - 1) * level


def starter_entry(type_id, zodiac):
    p = props(type_id, 1)
    p["zodiac_id"] = zodiac
    return {"id": type_id, "zodiac_id": zodiac, "name": "",
            "catch_threshold": p["catch_threshold"], "speed": p["speed"],
            **p}


def instance(m, on_team=0):
    """Full client view of an owned Moga (MogaFactory.innerCreate)."""
    level = m["level"]
    p = props(m["type"], level)
    xp = m["xp"]
    base = xp_for_level(level)
    nxt = xp_for_level(level + 1)
    mhp = p["hp"]
    return {
        "id": str(m["uid"]),
        "monster_id": m["type"],
        "name": m.get("name", ""),
        "hp": min(m.get("hp", mhp), mhp),
        "max_hp": mhp,
        "level": level,
        "xp": xp,
        "xp_this_level": xp - base,
        "xp_to_next_level": nxt - xp,
        "slot_contents": attacks.slot_contents(m["type"], p["zodiac_id"], level, m.get("used")),
        "on_team": int(on_team),  # team slot, 1-based; 0 = not on team
        "nap_end_time": 0,
        "storage_state": 0 if on_team else int(m.get("storage_state", 0)),  # 1 = in storage (MogaFactory)
        "catch_threshold": p["catch_threshold"],
        "props": p,
    }
