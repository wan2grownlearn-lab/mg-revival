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
import neighbours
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


# ---------------------------------------------------------------- buffs and debuffs
# HOUSE RULES (2026-12-13). What each effect does comes from the game's own text (data/en/buffs.xml,
# <status>); the numbers are ours. See NOTES.md "House buff rules". L = the effect's level (1-6).
BUFF_ROUNDS = 3


def _pct(base, step):
    return lambda L: (base + step * L) / 100.0


BIG, SMALL, CHANCE = _pct(10, 5), _pct(4, 2), _pct(30, 5)  # 15-40%, 6-16%, 35-60%
# Stat effects: name -> (stat, +1 raises / -1 lowers, size by level)
STAT_RULES = {
    "Strength": ("patk", 1, BIG), "Weakness": ("patk", -1, BIG),
    "Zodiac Strength": ("zatk", 1, BIG), "Zodiac Weakness": ("zatk", -1, BIG),
    "Armor": ("pdef", 1, BIG), "Vulnerability": ("pdef", -1, BIG),
    "Zodiac Armor": ("zdef", 1, BIG), "Zodiac Vulnerability": ("zdef", -1, BIG),
    "Fast Feet": ("dodge", 1, SMALL), "Clumsy": ("dodge", -1, SMALL),
    "Deadeye": ("acc", 1, SMALL), "Blind": ("acc", -1, SMALL),
    "Precision": ("crit", 1, SMALL), "Deaden": ("crit", -1, SMALL),
    "Swiftness": ("run", 1, _pct(5, 5)), "Slow": ("chased", 1, _pct(5, 5)),  # Slow: your foe escapes more easily
}
# Everything else is handled by name in the turn code below:
#   Poison      loses POISON(L) of max HP at the end of each of its turns
#   Disease     CHANCE(L) to lose SICK(L) of max HP at the end of each turn
#   Regenerate  heals POISON(L) of max HP at the end of each turn
#   Regrowth    CHANCE(L) to heal SICK(L) of max HP at the end of each turn
#   Confuse     TURN(L) chance to lose its turn
#   Time Warp   TURN(L) chance of an extra turn (the foe's next turn is skipped)
#   Vampire Embrace  heals BIG(L) of the damage it deals
#   Life Tap    CHANCE(L) to steal SICK(L) of the foe's max HP when it attacks
#   Shield of Thorns CHANCE(L) to hit back for BIG(L)+10% of the damage it takes
#   Healing Shield   CHANCE(L) to heal BIG(L)+10% of the damage it takes
#   Poison Trap CHANCE(L) to poison the attacker (Poison of the same level) when hit
#   Stoneskin   heals and raises HP by HP_UP(L) of max HP when cast (the client can't show HP above max)
#   Cripple     HP limit lowered by HP_UP(L) of max HP while it lasts (HP above it is lost)
POISON, SICK, TURN, HP_UP = _pct(3, 1.5), _pct(6, 2), _pct(10, 4), _pct(5, 3)
POISON_BUFF_ID, POISON_ICON = 38, 15  # buffs.xml: Poison 1 = id 38, +2 per level
RUN_BASE = 0.80


def _buff_info(slot):
    import attacks
    return next((b for b in attacks.BUFFS if str(b["id"]) == slot["id"]), None)


def attacks_name(info):
    import attacks
    return attacks.ATTACK_TO_BUFF_NAME.get(info["name"], info["name"])


def _fam(m):
    name, _, lvl = m["name"].rpartition(" ")
    return name, int(lvl or 1)


def _mod_entry(name, level, buff_id, icon, kind, rounds, max_hp=0):
    """Buff description in the client's BuffVO shape. result_type 3 (property modifier) needs a
    mod_function_bundle {f, i: stat, v: value, m: mode}; the client crashes without one.
    i "hp" with m 1 makes the client move the HP bar by v when the effect lands (Stoneskin, Cripple)."""
    if name in ("Stoneskin", "Cripple"):
        fn = {"f": 1, "i": "hp", "v": round(HP_UP(level) * max_hp) * (1 if name == "Stoneskin" else -1), "m": 1}
    else:
        stat, sign, size = STAT_RULES.get(name, ("pdef", 0, BIG))
        fn = {"f": 1, "i": stat, "v": round(sign * size(level), 3), "m": 2}
    return {"mod_type": 1 if kind == "buff" else 2, "id": buff_id, "name": f"{name} {level}",
            "duration": rounds, "chance": 100, "on_action": 3, "result_type": 3, "icon_id": icon,
            "zodiac_id": 0, "mod_function_bundle": fn}


def _stat(mods, key):
    total = 0.0
    for m in mods.values():
        name, L = _fam(m)
        rule = STAT_RULES.get(name)
        if rule and rule[0] == key:
            total += rule[1] * rule[2](L)
    return total


def _has(mods, family):
    return next(((k, m) for k, m in mods.items() if _fam(m)[0] == family), (None, None))


def _hp_cap(m, mods):
    """Max HP, lowered by Cripple."""
    full = moga.props(m["type"], m["level"])["hp"]
    _, c = _has(mods, "Cripple")
    return full - round(HP_UP(_fam(c)[1]) * full) if c else full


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
    crit = 1 if random.random() < max(0.0, CRIT_CHANCE + _stat(att_mods, "crit")) else 0
    if crit:
        dmg *= CRIT_MULT
    return max(1, int(round(dmg))), crit, 0


class _Side:
    """One fighter during a round: the Moga dict, its effects, and 1 (player) or 2 (wild)."""
    def __init__(self, m, mods, side):
        self.m, self.mods, self.side = m, mods, side


def _result(mod, on_action, result_type, affected, owner, value=0, mod_applied=None):
    """A mod_result entry: an existing effect doing something this round (client BuffResultVO).
    applies_to = whose HP/turn it touches (1 player, 2 wild); recipient 1 = that Moga owns the effect."""
    e = {k: v for k, v in mod.items() if k != "left"}
    e.update(on_action=on_action, result_type=result_type, applies_to=affected.side,
             recipient=1 if owner is affected else 2, value=int(value))
    if mod_applied:
        e["mod_applied"] = mod_applied
    if result_type == 1 and affected.m["hp"] <= 0:
        e["mod_kill"] = 1
    return e


def _change_hp(who, delta):
    before = who.m["hp"]
    if delta > 0:
        who.m["hp"] = min(max(before, _hp_cap(who.m, who.mods)), before + delta)
    else:
        who.m["hp"] = max(0, before + delta)
    return abs(who.m["hp"] - before)


def _act(me, foe, slot, log):
    """One move by `me` against `foe`. Applies damage or an effect and the effects that react to it
    (Vampire Embrace, Life Tap, Shield of Thorns, Healing Shield, Poison Trap). Returns the result dict."""
    out = {"attack": slot["id"], "damage": 0, "critical": 0, "attack_miss": 0}
    if int(slot["props"].get("equip_type", 1)) == 1:
        dmg, crit, miss = _hit(me.m["type"], me.m["level"], foe.m["type"], foe.m["level"], slot, me.mods, foe.mods)
        dmg = min(dmg, foe.m["hp"])
        foe.m["hp"] -= dmg
        out.update(damage=dmg, critical=crit, attack_miss=miss)
        if dmg <= 0:
            return out
        k, v = _has(me.mods, "Vampire Embrace")
        if v and me.m["hp"] > 0:
            healed = _change_hp(me, round(dmg * BIG(_fam(v)[1])))
            log.append(_result(v, 2, 2, me, me, healed))
        k, v = _has(me.mods, "Life Tap")
        if v and foe.m["hp"] > 0 and random.random() < CHANCE(_fam(v)[1]):
            steal = round(SICK(_fam(v)[1]) * moga.props(foe.m["type"], foe.m["level"])["hp"])
            taken = _change_hp(foe, -steal)
            log.append(_result(v, 2, 1, foe, me, taken))
            log.append(_result(v, 2, 2, me, me, _change_hp(me, taken)))
        k, v = _has(foe.mods, "Shield of Thorns")
        if v and random.random() < CHANCE(_fam(v)[1]):
            log.append(_result(v, 1, 1, me, foe, _change_hp(me, -round(dmg * (BIG(_fam(v)[1]) + 0.1)))))
        k, v = _has(foe.mods, "Healing Shield")
        if v and foe.m["hp"] > 0 and random.random() < CHANCE(_fam(v)[1]):
            log.append(_result(v, 1, 2, foe, foe, _change_hp(foe, round(dmg * (BIG(_fam(v)[1]) + 0.1)))))
        k, v = _has(foe.mods, "Poison Trap")
        if v and me.m["hp"] > 0 and random.random() < CHANCE(_fam(v)[1]):
            L = _fam(v)[1]
            pid = POISON_BUFF_ID + 2 * (L - 1)
            poison = _mod_entry("Poison", L, pid, POISON_ICON, "debuff", BUFF_ROUNDS)
            if str(pid) in me.mods:
                poison["already_on"] = 1
            me.mods[str(pid)] = dict(poison, left=BUFF_ROUNDS)
            log.append(_result(v, 1, 4, me, foe, 0, mod_applied=poison))
        return out
    info = _buff_info(slot)
    if not info or not info["buff_id"]:
        return out
    if info["kind"] == "debuff" and random.random() > float(slot["props"].get("accuracy", 0.8)) \
            + _stat(me.mods, "acc") - _stat(foe.mods, "dodge"):
        out["attack_miss"] = 1
        return out
    target = me if info["kind"] == "buff" else foe
    name = attacks_name(info)
    full = moga.props(target.m["type"], target.m["level"])["hp"]
    entry = _mod_entry(name, info["level"], info["buff_id"], info["icon"], info["kind"], BUFF_ROUNDS, full)
    key = str(info["buff_id"])
    if key in target.mods:
        entry["already_on"] = 1
    # One effect per family: a new level replaces the old one.
    old, _ = _has(target.mods, name)
    if old and old != key:
        del target.mods[old]
    target.mods[key] = dict(entry, left=BUFF_ROUNDS)
    if not entry.get("already_on"):
        if name == "Stoneskin":
            _change_hp(target, entry["mod_function_bundle"]["v"])
        elif name == "Cripple":
            target.m["hp"] = min(target.m["hp"], _hp_cap(target.m, target.mods))
    out["mod_applied"] = {str(target.side): entry}
    return out


def _round_end(me, log):
    """Effects that tick at the end of `me`'s turn: Poison, Disease, Regenerate, Regrowth."""
    full = moga.props(me.m["type"], me.m["level"])["hp"]
    for fam, sign, size, chance in (("Poison", -1, POISON, None), ("Disease", -1, SICK, CHANCE),
                                    ("Regenerate", 1, POISON, None), ("Regrowth", 1, SICK, CHANCE)):
        k, v = _has(me.mods, fam)
        if not v or me.m["hp"] <= 0:
            continue
        L = _fam(v)[1]
        if chance and random.random() >= chance(L):
            continue
        amount = _change_hp(me, sign * max(1, round(size(L) * full)))
        log.append(_result(v, 5, 1 if sign < 0 else 2, me, me, amount))


def _loses_turn(me, log):
    k, v = _has(me.mods, "Confuse")
    if v and random.random() < TURN(_fam(v)[1]):
        log.append(_result(v, 4, 5, me, me))
        return True
    return False


def _gains_turn(me, log):
    k, v = _has(me.mods, "Time Warp")
    if v and random.random() < TURN(_fam(v)[1]):
        log.append(_result(v, 4, 5, me, me))
        return True
    return False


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
            "max_damage": max(1, int(round(base))),
            "crit_chance": int(max(0.0, CRIT_CHANCE + _stat(att_mods, "crit")) * 100),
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


# ---------------------------------------------------------------- summons and Bonus Attacks
# Summons (client "purrcenaries", data/summons.txt): Claus (110) heals your Moga, Dexter (112) burns the
# wild one but never knocks it out ("keeps them alive for capturing"). One acts after the wild Moga's
# move each round, and one summon use lasts a number of battles. Amounts and lengths are house rules.
SUMMONS = {110: "heal", 112: "burn"}
SUMMON_ITEMS = {110: (110, 10), 112: (112, 10), 204: (110, 2), 206: (112, 2)}  # item: (summon, battles)
SUMMON_SHARE = 0.15  # of the target's full HP, per round
WHISTLE = "2"


def active_summon(save):
    for sid, left in save.get("active_mods", {}).items():
        if int(sid) in SUMMONS and int(left) > 0:
            return int(sid)
    return None


def activate_summon(save, item_id):
    """Use a summon item. Returns (summon id, battles added), or (None, error text)."""
    item_id = int(item_id)
    if item_id not in SUMMON_ITEMS:
        return None, "That item isn't a summon"
    inv = save.setdefault("inventory", {})
    if int(inv.get(str(item_id), 0)) <= 0:
        return None, "You don't have that summon"
    sid, battles = SUMMON_ITEMS[item_id]
    mods = save.setdefault("active_mods", {})
    for other in list(mods):  # one summon at a time (the client blocks a second one too)
        if int(other) in SUMMONS and int(other) != sid:
            mods.pop(other)
    mods[str(sid)] = int(mods.get(str(sid), 0)) + battles
    inv[str(item_id)] = int(inv[str(item_id)]) - 1
    return sid, battles


def _summon_act(b, me, me_id, w):
    """This round's summon action (battle_result.summon), or None. Changes HP in place."""
    sid = b.get("summon")
    if not sid or me["hp"] <= 0 or w["hp"] <= 0:
        return None
    if SUMMONS[sid] == "burn":
        target, m = w.get("uid", WILD_UID), w
        old = w["hp"]
        w["hp"] = max(1, old - max(1, int(moga.props(w["type"], w["level"])["hp"] * SUMMON_SHARE)))
    else:
        target, m = me_id, me
        old = me["hp"]
        cap = _hp_cap(me, b["mods"]["user"])
        me["hp"] = max(old, min(cap, old + max(1, int(moga.props(me["type"], me["level"])["hp"] * SUMMON_SHARE))))
    return {"type": sid, "effect": {"target_id": str(target), "old_hp": old, "new_hp": m["hp"]}}


def _bonus_attack(save, b, uid):
    """Whistle (6810 cmd 8): one of Nova's Moga makes a free hit at your Moga's level. It doesn't use up
    your turn and never knocks the wild Moga out (the client shows no win screen after a friend's hit)."""
    w, me = b["wild"], save["monsters"][uid]
    inv = save.setdefault("inventory", {})
    if int(inv.get(WHISTLE, 0)) <= 0:
        return [{"battle_state": _state_block(save, b), "battle_result": {"error": "No whistles"}}]
    inv[WHISTLE] = int(inv[WHISTLE]) - 1
    me["hp"] = me.get("hp", moga.props(me["type"], me["level"])["hp"])
    helper = random.choice(neighbours.nova_moga(me["level"]))
    slot = _slots(helper["type"], helper["level"], None)["1"]
    dmg, crit, miss = _hit(helper["type"], helper["level"], w["type"], w["level"], slot, {}, b["mods"]["wild"])
    start = w["hp"]
    w["hp"] = max(1, start - dmg)
    um = {"friend_id": neighbours.NOVA_ID, "friend_monster": moga.instance(helper),
          # The client plays this with one of YOUR Moga's moves (playerMonster.actions.getAction).
          "attack": _slots(me["type"], me["level"], me.get("used"))["1"]["id"],
          "damage": start - w["hp"], "critical": crit, "attack_miss": miss,
          "round_start_hp": me["hp"], "round_start_opponent_hp": start}
    return _response(save, b, {"success": 1, "user_monster": um, "whistle_lock": 1})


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
    if b.get("summon"):  # a summon lasts a number of battles
        mods = save.setdefault("active_mods", {})
        key = str(b["summon"])
        mods[key] = max(0, int(mods.get(key, 1)) - 1)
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
    if "summon" not in b:  # the summon active when the battle began fights in it
        b["summon"] = active_summon(save)
    w = b["wild"]
    uid = str(data.get("monster_id") or b.get("active") or save["team"][0])
    if cmd in (9, 10):
        return _response(save, b, {"success": 1})
    if cmd == 1:
        b["active"] = uid
        return _response(save, b, {"success": 1, "user_monster": {"id": uid}})
    if cmd == 5 and int(data.get("item_id", 0)) in SUMMON_ITEMS:  # summon called in mid-battle
        sid, info = activate_summon(save, data["item_id"])
        if sid is None:
            return [{"battle_state": _state_block(save, b), "battle_result": {"error": info}}]
        b["summon"] = sid
        return _response(save, b, {"success": 1, "user_monster": {"purrcenary_used": sid, "rounds_added": info}})
    if cmd == 5:  # use an item: does not use up the turn (the client goes straight back to input)
        return _use_item(save, b, data)
    if cmd == 8:  # Bonus Attack whistle: a free extra hit, once per turn
        b["active"] = b.get("active") or uid
        return _bonus_attack(save, b, str(b["active"]))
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

    U, W = _Side(me, mods_u, 1), _Side(w, mods_w, 2)
    ulog, wlog = [], []  # effects that act this round (client mod_result), player side and wild side
    acted = False
    wild_extra = b.pop("wild_extra", None)  # the wild Moga's Time Warp took this turn from you

    def win():
        um.update(won_round=1, won_battle=1)
        result["user_monster"] = um
        result["rewards"] = _share_xp(save, w, uid)
        save.setdefault("defeated_log", []).append(w["type"])
        quests.on_battle_won(save, b["loc"], w["type"])
        return _finish(save, b, result, True)

    def fainted(nm):
        nm["won_round"] = 1
        result["npc_monster"] = nm
        b["mods"]["user"] = {}
        b.pop("wild_extra", None)
        alive = [u for u in save["team"] if save["monsters"][str(u)].get("hp", 1) > 0]
        if not alive:
            nm["won_battle"] = 1
            return _finish(save, b, result, False)
        return _response(save, b, result)

    if cmd == 4:  # run away (Swiftness on you or Slow on the wild Moga make it easier)
        ok = random.random() < min(0.99, RUN_BASE + _stat(mods_u, "run") + _stat(mods_w, "chased"))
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
        if wild_extra:
            ulog.append(dict(_result(wild_extra, 4, 5, U, W), mod_type=2))  # shown as "lost a turn"
        elif not _loses_turn(U, ulog):  # Confuse
            slots = _slots(me["type"], me["level"], me.get("used"))
            slot = next((s for s in slots.values() if s["id"] == str(data.get("equip_id"))), slots["1"])
            if slot["quantity"] <= 0:
                slot = slots["1"]
            _use(me, slot)
            um.update(_act(U, W, slot, ulog))
            acted = True
    elif cmd == 6:  # voluntary switch: the enemy then attacks the new Moga
        um["tap_in"] = {"id": uid}

    if me["hp"] > 0 and w["hp"] > 0:
        _round_end(U, ulog)
    wild_turn = not (acted and me["hp"] > 0 and w["hp"] > 0 and _gains_turn(U, ulog))  # Time Warp
    if ulog:
        um["mod_result"] = ulog
    result["user_monster"] = um
    if w["hp"] == 0:
        return win()
    nm = {"round_start_hp": um["round_start_opponent_hp"], "round_start_opponent_hp": um["round_start_hp"]}
    if me["hp"] == 0:  # knocked out by its own effects or the wild Moga's Shield of Thorns
        return fainted(nm)
    if not wild_turn:
        return _response(save, b, result)

    # Wild Moga's turn.
    wild_acted = False
    if not _loses_turn(W, wlog):
        slot = _wild_move(w, mods_w, mods_u)
        _use(w, slot)
        nm.update(_act(W, U, slot, wlog))
        wild_acted = True
    summon = _summon_act(b, me, uid, w)  # the client plays it after the wild move, before its round end
    if summon:
        result["summon"] = summon
    if me["hp"] > 0 and w["hp"] > 0:
        _round_end(W, wlog)
        if wild_acted and _gains_turn(W, wlog):
            _, tw = _has(mods_w, "Time Warp")
            b["wild_extra"] = {k: v for k, v in tw.items() if k != "left"}
    if wlog:
        nm["mod_result"] = wlog
    result["npc_monster"] = nm
    if w["hp"] == 0:  # beaten by its own Poison or your Shield of Thorns
        return win()
    if me["hp"] == 0:
        return fainted(nm)
    return _response(save, b, result)