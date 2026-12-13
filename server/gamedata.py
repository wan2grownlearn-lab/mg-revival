"""Game data the original server held. Most of it is reconstructed (GUESS)."""
import json
import os
import time

import moga
import world

HERE = os.path.dirname(os.path.abspath(__file__))

ZODIAC_NAMES = {2: "Aries", 4: "Taurus", 6: "Gemini", 8: "Cancer", 10: "Leo", 12: "Virgo",
                14: "Libra", 16: "Scorpio", 18: "Sagittarius", 20: "Capricorn",
                22: "Aquarius", 24: "Pisces"}
ZODIAC_DATES = {2: ("03-21", "04-19"), 4: ("04-20", "05-20"), 6: ("05-21", "06-20"),
                8: ("06-21", "07-22"), 10: ("07-23", "08-22"), 12: ("08-23", "09-22"),
                14: ("09-23", "10-22"), 16: ("10-23", "11-21"), 18: ("11-22", "12-21"),
                20: ("12-22", "01-19"), 22: ("01-20", "02-18"), 24: ("02-19", "03-20")}

# Element of a sign, as the client computes it: (id >> 1) % 4
# 1 = fire (Aries, Leo, Sagittarius), 2 = earth, 3 = air, 0 = water.
# GUESS: element cycle. Each element hits the next one harder (+0.5) and the
# previous one softer (-0.5).
BEATS = {0: 1, 1: 3, 3: 2, 2: 0}  # water > fire > air > earth > water


def element(zid):
    return (zid >> 1) % 4


def zodiac_signs():
    signs = {}
    for zid, name in ZODIAC_NAMES.items():
        mods = {}
        for other in ZODIAC_NAMES:
            if BEATS[element(zid)] == element(other):
                mods[str(other)] = "0.5"
            elif BEATS[element(other)] == element(zid):
                mods[str(other)] = "-0.5"
            else:
                mods[str(other)] = "0"
        start, end = ZODIAC_DATES[zid]
        signs[str(zid)] = {"id": zid, "name": name, "description": "",
                           "start_date": start, "end_date": end, "modifiers": mods}
    return signs


STARTERS = moga.STARTERS


def starter_monsters():
    out = {}
    for zid, ids in STARTERS.items():
        out[str(zid)] = [moga.starter_entry(mid, zid) for mid in ids]
    return out


def new_save(user_id, zodiac, moga_id, name):
    return {
        "user_id": user_id,
        "zodiac": zodiac,
        "created": int(time.time()),
        "basic_currency": 100,
        "premium_currency": 0,
        "current_location": 0,
        "next_moga_uid": 3,
        # The original server pre-granted the tutorial's Huey (28) as the second Moga;
        # BattleTutorialMediator renames ranch.mogas[1] after the scripted capture.
        "monsters": {"1": {"uid": 1, "type": moga_id, "name": name or "", "level": 1, "xp": 0},
                     "2": {"uid": 2, "type": 28, "name": "Huey", "level": 1, "xp": 0}},
        "team": [1, 2],
        # GUESS starting items: item ids from ItemEnum.as (2 whistle, 4 coffee, 6 seed)
        "inventory": {"2": 5, "4": 5, "6": 10},
        "completed_tutorials": {},
        "location_log": [],
        "battle_log": [],
    }


def ranch(save):
    team = save.get("team", [])[:3]  # client MAX_TEAM_SIZE is 3
    mons = []
    for uid, m in save["monsters"].items():
        slot = team.index(int(uid)) + 1 if int(uid) in team else 0
        mons.append(moga.instance(m, slot))
    now = int(time.time())
    return {
        "monsters": mons,
        "whistle_tree_count": 0,
        "last_watered": now,
        "whistle_tree_withers_on": now + 86400,
        "last_harvested": now,
        "next_harvestable": now + 3600,
        "harvest_period": 3600,
    }


TRIAL_OF = {"204": 110, "206": 112}  # summon trials (Claus, Dexter) top up the full summon


def inventory(save):
    return {str(k): {"quantity": int(q),
                     "props": {"detail_bundle": {"compatible": [TRIAL_OF[str(k)]]} if str(k) in TRIAL_OF else {}}}
            for k, q in save.get("inventory", {}).items()}


def by_zone(ids):
    out = {}
    for i in ids:
        out.setdefault(str(world.ZONE_OF.get(int(i), 2)), []).append(int(i))
    return out


def user_data(save):
    return {
        "time_now": int(time.time()),
        "events": {},
        "inventory": inventory(save),
        "decorations": {},
        "user": {
            "user_id": save["user_id"],
            "basic_currency": save["basic_currency"],
            "premium_currency": save["premium_currency"],
            "gcash_currency": 0,
            "gcash_conversion_rate": 1,
            "zodiac": save["zodiac"],
            "has_shared": True,
            "active_mods": save.get("active_mods", {}),  # {summonId: battles left} (PlayerModel.resetMods)
            "completed_tutorials": save["completed_tutorials"],
            "preferences": {},
            "current_location": save["current_location"],
        },
        "pvp": {},
        "pvp_count": 0,
        "ranch": ranch(save),
        "zodiacs": zodiac_signs(),
        "recurring_grants": save.get("recurring", {}),
        "open_zones": [2, 4, 6, 8],
        "whistle_assists": {},
        "location_log": by_zone(save["location_log"]),
        # Zone entrances count as cleared once walked through (both ends visited): the client jumps
        # through them without a battle, so they could never be won.
        "battle_log": by_zone(save["battle_log"] + [g for g, other in sorted(world.GATE_PAIRS.items())
                                                    if g in save["location_log"] and other in save["location_log"]
                                                    and g not in save["battle_log"]]),
    }


def world_data():
    return world.world_data()


def _dex_species():
    """Species the Dex lists: every Moga in the client's monsters.xml whose three Dex pictures exist
    (a missing picture would leave the Team screen loading forever)."""
    import re
    game = os.path.join(os.path.dirname(HERE), "monster galaxy complete assets", "completo")
    text = open(os.path.join(game, "data", "en", "monsters.xml"), encoding="utf-8-sig").read()
    ids = [int(re.search(r'id="(\d+)"', tag).group(1)) for tag in re.findall(r"<monster [^>]*>", text)
           if 'id="' in tag]  # attribute order varies (some entries put name first)
    need = ("assets/monsters/icon/%d.swf", "images/monster_thumb/thumb_L_%d.png", "assets/monsters/portrait/%d.swf")
    return [i for i in ids if all(os.path.exists(os.path.join(game, p % i)) for p in need)]


DEX_SPECIES = _dex_species()
_SERIES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "series.json")
SERIES = json.load(open(_SERIES_FILE))["series"] if os.path.exists(_SERIES_FILE) else {}


def dex_data(save, only=None):
    """6804 reply: {speciesId: {position, rarity, zodiac, catch_threshold (archetype id), mogas: {uid: 1}}}."""
    owned = {}
    for uid, m in save["monsters"].items():
        owned.setdefault(int(m["type"]), {})[str(uid)] = 1
    # Every species (unowned ones show greyed out). The screen opens once the reply and its own files are in;
    # species pictures load afterwards, so the full list doesn't delay opening.
    ids = list(DEX_SPECIES) + [t for t in owned if t not in DEX_SPECIES]
    if only:
        ids = [i for i in ids if i in only]
    out = {}
    for t in ids:
        sp = moga.species(t)
        # "position" is the Team screen series button (0 Basic, 1 Advanced, 2 Premium and Event, 3 Evolution),
        # from data/series.json (wiki/build_series.py). Series must start at 0 with no gaps, or the Team
        # screen crashes (DexUI.set data); the full reply always has Moga in 0-3.
        out[str(t)] = {"position": SERIES.get(str(t), 0), "rarity": sp["rarity"], "zodiac": int(sp["zodiac"]),
                       "catch_threshold": sp["archetype"], "mogas": owned.get(t, {})}
    return out
