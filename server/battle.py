"""Wild Moga battles (GSI 6810). Protocol read from the client; see NOTES.md "Battle protocol".

Who appears where: wild lists from the wiki (data/locations.json) plus the blog's per-Moga
locations (data/blog_moga.json). Damage, hit, catch and XP formulas are GUESSES: the original
server's numbers are lost. They use the client's own class/rarity multipliers (moga.props).
"""
import json
import os
import random
import re
import time

import moga
import quests
import world

HERE = os.path.dirname(os.path.abspath(__file__))
WILD_UID = 900000  # ids for wild Moga, kept apart from owned ones


def _key(s):
    return re.sub(r"[^a-z]", "", s.lower())


def _encounter_table():
    table = {lid: list(v.get("moga", [])) for lid, v in world.LOCATIONS.items()}
    by_name = {_key(v["name"]): lid for lid, v in world.LOCATIONS.items()}
    for mid, b in moga.BLOG.items():
        for place in b.get("locations", []):
            lid = by_name.get(_key(place))
            if lid is not None and mid not in table.setdefault(lid, []):
                table[lid].append(mid)
    return table


ENCOUNTERS = _encounter_table()
STARTER_IDS = {m for ids in moga.STARTERS.values() for m in ids}


def wild_pool(loc):
    pool = [m for m in ENCOUNTERS.get(loc, []) if moga.species(m)["rarity"] < 7]
    if pool:
        return pool
    # No list for this stop: borrow from the nearest stops that have one.
    for n in sorted(world.NEIGHBOURS.get(loc, ()), key=lambda n: abs(n - loc)):
        if ENCOUNTERS.get(n):
            return ENCOUNTERS[n]
    return [202]  # Beefee


def _weighted_pick(pool):
    # Common Moga show up more often than rare ones. GUESS.
    weights = [max(1, 8 - moga.species(m)["rarity"]) ** 2 for m in pool]
    return random.choices(pool, weights)[0]


# ---------------------------------------------------------------- state helpers

def _wild_instance(w, mods=None):
    inst = moga.instance({"uid": w.get("uid", WILD_UID), "type": w["type"], "name": w["name"], "level": w["level"],
                          "xp": moga.xp_for_level(w["level"]), "hp": w["hp"], "used": w.get("used")})
    # catch_threshold on an instance is the client's archetype id: leave it alone.
    # battle_status.can_tame turns the middle "YOUR TURN" dial into the CAPTURE button.
    inst["battle_status"] = dict(_battle_status(mods or {}), can_tame=1)
    return inst


def _threshold(max_hp):
    return max(1, max_hp // 2)  # "weakened" below half HP. GUESS.


def catch_percentage(w):
    """Chance (0-100) that a Star Seed works, from HP left and rarity. GUESS."""
    mhp = moga.props(w["type"], w["level"])["hp"]
    rarity = moga.species(w["type"])["rarity"]
    hurt = 1 - w["hp"] / mhp
    base = max(5, 60 - 7 * rarity)
    return int(min(95, base * (0.3 + 1.2 * hurt)))


def _inner(b, w):
    return {"id": b["id"], "battle_type": 1, "battle_start": b["start"] * 1000, "battle_end": b.get("end"),
            "catch_threshold": _threshold(moga.props(w["type"], w["level"])["hp"]),
            "rarity": moga.species(w["type"])["rarity"], "catch_percentage": catch_percentage(w),
            "friend_monster_participation": {}}


def _team_instances(save, active=None, mods=None):
    out = []
    for slot, uid in enumerate(save["team"][:3], 1):
        m = save["monsters"].get(str(uid))
        if m:
            inst = moga.instance(m, slot)
            inst["battle_status"] = _battle_status(mods if str(uid) == str(active) and mods else {})
            out.append(inst)
    return out


def _state_block(save, b):
    mods = b.get("mods", {})
    return {"battle_state": _inner(b, b["wild"]), "npc_monster_roster": [_wild_instance(b["wild"], mods.get("wild"))],
            "user_monster_roster": _team_instances(save, b.get("active"), mods.get("user"))}


def _team_top_level(save):
    return max((save["monsters"][str(u)]["level"] for u in save["team"] if str(u) in save["monsters"]), default=1)


def encounter_for_travel(save, loc):
    """Create a wild encounter for this stop and return the travel reply's `battle` block."""
    if loc == 0:
        save.pop("battle", None)
        return None
    target = world.target_level(loc)
    t = _weighted_pick(wild_pool(loc))
    # The active capture/defeat quest's Moga shows up half the time at the quest's stops.
    qid = quests._active(save)
    if qid:
        q = quests.Q[qid]
        if q["type"] in (quests.HUNT, quests.CAPTURE) and (loc in q["locations"] or not q["locations"])                 and random.random() < 0.5:
            t = int(random.choice(list(q["goals"])))
    level = max(1, target + random.randint(-1, 1))
    # The client only allows a Star Seed when the wild Moga is not above your Moga's level.
    # Keep wild Moga at or below your best Moga unless the area is clearly beyond you (2+ levels).
    # Compare with your lead Moga (the client compares with the Moga you send out).
    lead = save["monsters"].get(str(save["team"][0])) if save["team"] else None
    top = lead["level"] if lead else _team_top_level(save)
    if target <= top + 2:
        level = min(level, top)
    name = moga.WIKI.get(t, {}).get("name") or moga.BLOG.get(t, {}).get("name") or ""
    name = re.sub(r"\s*\(.*\)", "", name)
    # Each wild Moga needs its own id: the client caches Moga by id and would reuse the last wild one.
    uid = WILD_UID + (int(time.time() * 1000) % 99991)
    w = {"uid": uid, "type": t, "level": level, "name": name, "hp": moga.props(t, level)["hp"], "used": {}}
    b = {"id": str(int(time.time() * 1000)), "start": int(time.time()), "loc": loc, "wild": w, "active": None,
         "mods": {"user": {}, "wild": {}}}
    save["battle"] = b
    return {"battle_state": _inner(b, w), "npc_monster_roster": [_wild_instance(w)], "npc": None,
            "estimates": estimates(save, b)}


# ---------------------------------------------------------------- combat

def _element(zid):
    return (int(zid) >> 1) % 4  # 1 fire, 2 earth, 3 air, 0 water


BEATS = {0: 1, 1: 3, 3: 2, 2: 0}  # water > fire > air > earth > water (house rule, same as gamedata)


# ---------------------------------------------------------------- damage rules
# HOUSE RULES (2026-12-13). The original damage formula is lost, so these are our own.
# See NOTES.md "House damage rules". Tune the numbers here; everything else follows.
#   damage = level scale x power / POWER_SCALE x stat ratio x buffs x element x crit x random
POWER_SCALE = 30          # a move of power P takes about P/30 of an equal-level Moga's HP
STAT_EXP = 0.35           # how much attack vs defense matters (0 = not at all, 1 = fully)
STAT_MIN, STAT_MAX = 0.6, 1.7   # limits of the stat ratio, so no matchup is hopeless
ELEMENT_STRONG, ELEMENT_WEAK = 1.5, 0.67   # zodiac moves only
CRIT_CHANCE, CRIT_MULT = 0.10, 1.5
RANDOM_MIN = 0.85         # each hit rolls 85-100% of its damage
MIN_HIT, MAX_HIT = 0.20, 0.99   # hit chance limits after buffs


def _zodiac_mult(att_zid, def_zid):
    a, d = _element(att_zid), _element(def_zid)
    if BEATS[a] == d:
        return ELEMENT_STRONG
    if BEATS[d] == a:
        return ELEMENT_WEAK
    return 1.0


def _level_scale(level):
    return 30 + 7 * level  # same growth as max HP, so fights take about as many hits at every level


def _damage_base(att_type, att_level, def_type, def_level, slot, att_mods, def_mods):
    """Damage before crit and the random roll, the element multiplier, and the hit chance."""
    sp = slot["props"]
    pa, pd = moga.props(att_type, att_level), moga.props(def_type, def_level)
    zodiac = int(sp.get("equip_sub_type", 1)) == 2
    atk = pa["zodiac_attack"] if zodiac else pa["physical_attack"]
    dfn = pd["zodiac_defense"] if zodiac else pd["physical_defense"]
    ratio = min(STAT_MAX, max(STAT_MIN, (atk / max(1, dfn)) ** STAT_EXP))
    buffs = max(0.3, 1 + _stat(att_mods, "zatk" if zodiac else "patk")) \
        / max(0.3, 1 + _stat(def_mods, "zdef" if zodiac else "pdef"))
    elem = _zodiac_mult(pa["zodiac_id"], pd["zodiac_id"]) if zodiac else 1.0
    base = _level_scale(att_level) * float(sp.get("damage", 5)) / POWER_SCALE * ratio * buffs * elem
    acc = float(sp.get("accuracy", 0.9)) + _stat(att_mods, "acc") - _stat(def_mods, "dodge")
    return base, elem, min(MAX_HIT, max(MIN_HIT, acc))


# Buff/debuff effects. Names and ids come from the client's buffs.xml; the numbers are GUESSES.
# Each effect changes stats of the Moga that carries it, per level of the move:
#   patk/pdef/zatk/zdef: attack/defense multipliers, acc: own hit chance, dodge: chance to be missed.
# HP-over-time effects (Poison, Regenerate, ...) are approximated as stat changes, because the
# client animates HP only from attack results.
EFFECTS = {
    "Clumsy": {"dodge": -0.10}, "Blind": {"acc": -0.15}, "Confuse": {"acc": -0.20},
    "Weakness": {"patk": -0.20}, "Zodiac Weakness": {"zatk": -0.20},
    "Vulnerability": {"pdef": -0.20}, "Zodiac Vulnerability": {"zdef": -0.20},
    "Slow": {"dodge": -0.08, "acc": -0.05}, "Cripple": {"patk": -0.10, "dodge": -0.05},
    "Deaden": {"zatk": -0.15, "zdef": -0.10}, "Poison": {"pdef": -0.10, "zdef": -0.10},
    "Disease": {"patk": -0.10, "zatk": -0.10},
    "Armor": {"pdef": 0.25}, "Stoneskin": {"pdef": 0.25}, "Zodiac Armor": {"zdef": 0.25},
    "Strength": {"patk": 0.25}, "Zodiac Strength": {"zatk": 0.25},
    "Happy Feet": {"dodge": 0.10}, "Fast Feet": {"dodge": 0.10}, "Swiftness": {"dodge": 0.08, "acc": 0.05},
    "Deadeye": {"acc": 0.10, "patk": 0.05}, "Precision": {"acc": 0.15},
    "Regenerate": {"pdef": 0.10, "zdef": 0.10}, "Regrowth": {"pdef": 0.10, "zdef": 0.10},
    "Healing Shield": {"pdef": 0.15, "zdef": 0.15}, "Shield of Thorns": {"pdef": 0.20},
    "Vampire Embrace": {"patk": 0.10, "zatk": 0.10}, "Life Tap": {"zatk": 0.15},
    "Poison Trap": {"zdef": 0.20}, "Time Warp": {"dodge": 0.05, "acc": 0.05},
}
BUFF_ROUNDS = 3  # GUESS


def _buff_info(slot):
    import attacks
    return next((b for b in attacks.BUFFS if str(b["id"]) == slot["id"]), None)


def _mod_entry(info, rounds):
    """Buff description in the client's BuffVO shape. result_type 3 (property modifier) needs a
    mod_function_bundle {f, i: stat, v: value, m: mode}; the client crashes without one."""
    eff = EFFECTS.get(attacks_name(info), {})
    stat, val = next(iter(eff.items()), ("pdef", 0))
    return {"mod_type": 1 if info["kind"] == "buff" else 2, "id": info["buff_id"],
            "name": f'{attacks_name(info)} {info["level"]}', "duration": rounds, "chance": 100,
            "on_action": 3, "result_type": 3, "icon_id": info["icon"], "zodiac_id": 0,
            "mod_function_bundle": {"f": 1, "i": stat, "v": round(val * info["level"], 3), "m": 2}}


def attacks_name(info):
    import attacks
    return attacks.ATTACK_TO_BUFF_NAME.get(info["name"], info["name"])


def _stat(mods, key):
    total = 0.0
    for m in mods.values():
        total += EFFECTS.get(m["name"].rsplit(" ", 1)[0], {}).get(key, 0) * int(m["name"].rsplit(" ", 1)[1])
    return total


def _battle_status(mods):
    """battle_status block for a roster entry: can_tame plus buff icons and rounds left."""
    st = {"status": 1, "buffs": {}, "debuffs": {}, "props": {}}
    for key, m in mods.items():
        # The client shows (duration - count): count is rounds already USED, not rounds left.
        (st["buffs"] if m["mod_type"] == 1 else st["debuffs"])[key] = m["duration"] - m["left"]
        st["props"][key] = {k: v for k, v in m.items() if k != "left"}
    return st


def _hit(att_type, att_level, def_type, def_level, slot, att_mods, def_mods):
    """Resolve one damaging attack. Returns (damage, critical, miss)."""
    dmg, _, acc = _damage_base(att_type, att_level, def_type, def_level, slot, att_mods, def_mods)
    if random.random() > acc:
        return 0, 0, 1
    dmg *= random.uniform(RANDOM_MIN, 1.0)
    crit = 1 if random.random() < CRIT_CHANCE else 0
    if crit:
        dmg *= CRIT_MULT
    return max(1, int(round(dmg))), crit, 0


def _act(attacker, defender, slot, mods_self, mods_other, side_self, side_other):
    """One move by `attacker`. Applies damage or a buff. Returns the result dict (no hp fields)."""
    out = {"attack": slot["id"], "damage": 0, "critical": 0, "attack_miss": 0}
    if int(slot["props"].get("equip_type", 1)) == 1:
        dmg, crit, miss = _hit(attacker["type"], attacker["level"], defender["type"], defender["level"],
                               slot, mods_self, mods_other)
        defender["hp"] = max(0, defender["hp"] - dmg)
        out.update(damage=dmg, critical=crit, attack_miss=miss)
        return out
    info = _buff_info(slot)
    if not info or not info["buff_id"]:
        return out
    if info["kind"] == "debuff" and random.random() > float(slot["props"].get("accuracy", 0.8)) \
            + _stat(mods_self, "acc") - _stat(mods_other, "dodge"):
        out["attack_miss"] = 1
        return out
    entry = _mod_entry(info, BUFF_ROUNDS)
    target_mods, target_side = (mods_self, side_self) if info["kind"] == "buff" else (mods_other, side_other)
    key = str(info["buff_id"])
    if key in target_mods:
        entry["already_on"] = 1
    target_mods[key] = dict(entry, left=BUFF_ROUNDS)
    out["mod_applied"] = {str(target_side): entry}
    return out


def _tick(mods):
    for key in list(mods):
        mods[key]["left"] -= 1
        if mods[key]["left"] <= 0:
            del mods[key]


def _slots(type_id, level, used):
    zid = moga.props(type_id, level)["zodiac_id"]
    import attacks
    return attacks.slot_contents(type_id, zid, level, used)


def _wild_move(w, mods_wild, mods_user):
    slots = _slots(w["type"], w["level"], w.get("used"))
    usable = [s for s in slots.values() if s["quantity"] > 0]
    dmg = [s for s in usable if int(s["props"].get("equip_type", 1)) == 1]
    buffs = [s for s in usable if int(s["props"].get("equip_type", 1)) != 1]
    # Sometimes use the buff/debuff move if its effect isn't already running. GUESS: 25%.
    for s in buffs:
        info = _buff_info(s)
        on = mods_wild if info and info["kind"] == "buff" else mods_user
        if info and str(info["buff_id"]) not in on and random.random() < 0.25:
            return s
    return random.choice(dmg) if dmg else slots["1"]


def _use(m, slot):
    used = m.setdefault("used", {})
    used[slot["id"]] = used.get(slot["id"], 0) + 1


def _xp_gain(w):
    return 8 + 4 * w["level"] + 3 * moga.species(w["type"])["rarity"]  # GUESS


def _share_xp(save, w, winner=None):
    """House rule: the Moga that defeats the enemy gets full XP, the rest of the team half.
    After a capture (winner None) the whole team gets half."""
    full = _xp_gain(w)
    out = {}
    for u in save["team"][:3]:
        if str(u) in save["monsters"]:
            out[str(u)] = _award_xp(save, u, full if str(u) == str(winner) else full // 2)
    return out


def _award_xp(save, uid, amount):
    m = save["monsters"][str(uid)]
    before = m["level"]
    m["xp"] += amount
    while m["xp"] >= moga.xp_for_level(m["level"] + 1) and m["level"] < 60:
        m["level"] += 1
    m["hp"] = min(m.get("hp", 10 ** 6), moga.props(m["type"], m["level"])["hp"])
    # WinResultVO: leveled_up must be {old_level, new_level} (a bare 1 crashes LevelupRewardVO); level = level before.
    up = {"old_level": before, "new_level": m["level"]} if m["level"] > before else 0
    return {"leveled_up": up, "level": before, "level_up_grants": {}}


def _estimate(att_type, att_level, def_type, def_level, slot, att_mods, def_mods):
    base, elem, acc = _damage_base(att_type, att_level, def_type, def_level, slot, att_mods, def_mods)
    return {"chance": int(acc * 100), "min_damage": max(1, int(base * RANDOM_MIN)),
            "max_damage": max(1, int(round(base))), "crit_chance": int(CRIT_CHANCE * 100),
            "zodiac_mod": 0.5 if elem > 1 else -0.5 if elem < 1 else 0}


def estimates(save, b):
    """Hit chance / damage preview per Moga: {mogaId: {attackId: {...}, bonus}, master_seed_cost}.
    The client needs an entry for every Moga in the fight (tooltips read it)."""
    w, mods = b["wild"], b.get("mods", {"user": {}, "wild": {}})
    active = str(b.get("active") or save["team"][0])
    out = {"master_seed_cost": master_seed_cost(w)}
    for uid in save["team"]:
        m = save["monsters"].get(str(uid))
        if not m:
            continue
        um = mods["user"] if str(uid) == active else {}
        slots = _slots(m["type"], m["level"], m.get("used"))
        e = {slots[k]["id"]: _estimate(m["type"], m["level"], w["type"], w["level"], slots[k], um, mods["wild"])
             for k in ("1", "2")}
        e["bonus"] = {"chance": 0}
        out[str(uid)] = e
    me = save["monsters"].get(active)
    if me:
        slots = _slots(w["type"], w["level"], w.get("used"))
        e = {slots[k]["id"]: _estimate(w["type"], w["level"], me["type"], me["level"], slots[k], mods["wild"], mods["user"])
             for k in ("1", "2")}
        e["bonus"] = {"chance": 0}
        out[str(w.get("uid", WILD_UID))] = e
    return out


def _items():
    """Item id -> (category, amount) from the client's items.txt."""
    import attacks
    path = os.path.join(attacks.DATA, "en", "items.txt")
    out = {}
    text = open(path, encoding="utf-8-sig").read()
    for m in re.finditer(r"\[ITEM - (\d+)\](.*?)(?=\[ITEM|\Z)", text, re.S):
        d = dict(re.findall(r"^\s*([A-Z_]+)\s+(.*?)\s*$", m.group(2), re.M))
        amount = re.match(r"(\d+) HP", d.get("NAME", ""))
        out[int(m.group(1))] = (d.get("CATEGORY", ""), int(amount.group(1)) if amount else 0)
    return out


ITEMS = _items()


def apply_item(save, m, item_id):
    """Use an item on an owned Moga (in or out of battle). Returns (ok, hp_increase or error)."""
    cat, amount = ITEMS.get(int(item_id), ("", 0))
    inv = save["inventory"]
    if int(inv.get(str(item_id), 0)) <= 0:
        return False, "You don't have that item"
    full = moga.props(m["type"], m["level"])["hp"]
    hp = m.get("hp", full)
    if cat == "coffee":  # full HP and all attacks back, even when fainted
        m["hp"] = full
        m.pop("used", None)
        gained = full - hp
    elif cat == "hpPotion":
        if hp <= 0:
            return False, "Only works on conscious Moga"
        m["hp"] = min(full, hp + amount)
        gained = m["hp"] - hp
    elif cat == "apPotion":  # Fizzy Cola: attacks back
        m.pop("used", None)
        gained = 0
    else:
        return False, "That item can't be used here"
    inv[str(item_id)] = int(inv[str(item_id)]) - 1
    return True, gained


def _use_item(save, b, data):
    target = str(data.get("applies_to") or b.get("active"))
    m = save["monsters"].get(target)
    if not m:
        return [{"battle_state": _state_block(save, b), "battle_result": {"error": "No such Moga"}}]
    ok, info = apply_item(save, m, data.get("item_id", 4))
    if not ok:
        return [{"battle_state": _state_block(save, b), "battle_result": {"error": info}}]
    return _response(save, b, {"success": 1, "user_monster": {"applied_to": target, "hp_increase": info,
                                                              "item_used": int(data.get("item_id", 4))}})


def master_seed_cost(w):
    return 5 + 10 * moga.species(w["type"])["rarity"]  # GUESS


def _response(save, b, result):
    if not b.get("end"):
        result["estimates"] = estimates(save, b)
    return [{"battle_state": _state_block(save, b), "battle_result": result, "events": {},
             "quests": quests.current(save)}]


def _finish(save, b, result, won):
    """End the battle. A win (defeat or capture) counts as beating this stop, which unlocks the next."""
    if won and b["loc"] not in save.setdefault("battle_log", []):
        save["battle_log"].append(b["loc"])
    b["end"] = int(time.time() * 1000)
    out = _response(save, b, result)
    save.pop("battle", None)
    return out


def _capture(save, b, um, result):
    w = b["wild"]
    new_uid = save["next_moga_uid"]
    save["next_moga_uid"] += 1
    save["monsters"][str(new_uid)] = {"uid": new_uid, "type": w["type"], "name": w["name"],
                                      "level": w["level"], "xp": moga.xp_for_level(w["level"]), "hp": w["hp"]}
    if len(save["team"]) < 3:  # client MAX_TEAM_SIZE is 3; more crashes it on load
        save["team"].append(new_uid)
    um.update(caught=1, monster_tamed=moga.instance(save["monsters"][str(new_uid)]))
    result["user_monster"] = um
    _share_xp(save, w)  # capture: whole team gets half XP (the client shows no XP screen here)
    save.setdefault("captured_log", []).append(w["type"])
    quests.on_capture(save, w["type"])
    return _finish(save, b, result, True)


# ---------------------------------------------------------------- commands

def handle(save, args):
    """6810 entry point: args = [battle_id, command, json]."""
    b = save.get("battle")
    cmd = int(args[1]) if len(args) > 1 else 9
    data = args[2] if len(args) > 2 else {}
    if isinstance(data, str):
        data = json.loads(data) if data else {}
    if not b:
        return [{"battle_state": None, "battle_result": {"error": "no battle"}}]
    b.setdefault("mods", {"user": {}, "wild": {}})
    w = b["wild"]
    uid = str(data.get("monster_id") or b.get("active") or save["team"][0])
    if cmd in (9, 10):
        return _response(save, b, {"success": 1})
    if cmd == 1:
        b["active"] = uid
        return _response(save, b, {"success": 1, "user_monster": {"id": uid}})
    if cmd == 5:  # use an item: does not use up the turn (the client goes straight back to input)
        return _use_item(save, b, data)
    if cmd == 6:  # tap out: monster_id is the Moga coming IN
        old = save["monsters"].get(str(b.get("active")))
        fainted = not old or old.get("hp", 1) <= 0
        b["active"] = uid
        b["mods"]["user"] = {}
        if fainted:  # choosing the next Moga after a faint: no enemy turn, tap_in is a plain id
            return _response(save, b, {"success": 1, "user_monster": {"tap_in": uid}})
    elif uid != b.get("active"):
        b["active"] = uid
        b["mods"]["user"] = {}
    me = save["monsters"][uid]
    me["hp"] = me.get("hp", moga.props(me["type"], me["level"])["hp"])
    mods_u, mods_w = b["mods"]["user"], b["mods"]["wild"]
    _tick(mods_u)  # effects from earlier rounds count down; new ones start at full length
    _tick(mods_w)
    result = {"success": 1}
    um = {"round_start_hp": me["hp"], "round_start_opponent_hp": w["hp"]}

    if cmd == 4:  # run away
        ok = random.random() < 0.8  # GUESS
        um["ran_away"] = 1 if ok else 0
        result["user_monster"] = um
        if ok:
            return _finish(save, b, result, False)
    elif cmd == 7 and data.get("master_seed"):  # Moga Cash capture: always works (client expects that)
        cost = master_seed_cost(w)
        save["premium_currency"] = max(0, save.get("premium_currency", 0) - cost)
        return _capture(save, b, um, result)
    elif cmd == 7:  # Star Seed
        seeds = save["inventory"].get("6", 0)
        if seeds <= 0:
            return [{"battle_state": _state_block(save, b), "battle_result": {"error": "no seeds"}}]
        save["inventory"]["6"] = seeds - 1
        if random.random() * 100 < catch_percentage(w):
            return _capture(save, b, um, result)
        um["caught"] = 0
    elif cmd == 2:  # attack or buff move
        slots = _slots(me["type"], me["level"], me.get("used"))
        slot = next((s for s in slots.values() if s["id"] == str(data.get("equip_id"))), slots["1"])
        if slot["quantity"] <= 0:
            slot = slots["1"]
        _use(me, slot)
        um.update(_act(me, w, slot, mods_u, mods_w, 1, 2))
        if w["hp"] == 0:
            um.update(won_round=1, won_battle=1)
            result["user_monster"] = um
            result["rewards"] = _share_xp(save, w, uid)
            save.setdefault("defeated_log", []).append(w["type"])
            quests.on_battle_won(save, b["loc"], w["type"])
            return _finish(save, b, result, True)
    elif cmd == 6:  # voluntary switch: the enemy then attacks the new Moga
        um["tap_in"] = {"id": uid}
    # whistles (8): not simulated yet; they just use up the turn

    # Wild Moga's turn.
    result["user_monster"] = um
    slot = _wild_move(w, mods_w, mods_u)
    _use(w, slot)
    nm = {"round_start_hp": um["round_start_opponent_hp"], "round_start_opponent_hp": um["round_start_hp"]}
    nm.update(_act(w, me, slot, mods_w, mods_u, 2, 1))
    result["npc_monster"] = nm
    if me["hp"] == 0:
        nm["won_round"] = 1
        b["mods"]["user"] = {}
        alive = [u for u in save["team"] if save["monsters"][str(u)].get("hp", 1) > 0]
        if not alive:
            nm["won_battle"] = 1
            return _finish(save, b, result, False)
    return _response(save, b, result)
