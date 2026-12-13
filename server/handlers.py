"""Answers for each GSI method the client calls.

Method numbers come from com/gaiaonline/monster/service/GSIDataService.as.
Anything marked GUESS is reconstructed: the original server data is lost.
"""
import json
import os
import time

import gamedata
import battle
import moga
import neighbours
import quests
import spins
import world

HERE = os.path.dirname(os.path.abspath(__file__))
SAVE_PATH = os.environ.get("MG_SAVE") or os.path.join(HERE, "save.json")  # MG_SAVE: test copy
USER_ID = "1"


# ---------------------------------------------------------------- save file
def _retry(fn):
    # Windows can briefly lock the file (antivirus, indexer, a replace in progress): try again.
    for i in range(20):
        try:
            return fn()
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.05)


def load_save():
    if os.path.isfile(SAVE_PATH):
        def read():
            with open(SAVE_PATH, encoding="utf-8") as f:
                return json.load(f)
        return _retry(read)
    return None


def write_save(save):
    tmp = SAVE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(save, f, indent=1)
    _retry(lambda: os.replace(tmp, SAVE_PATH))


# ---------------------------------------------------------------- startup flashvars
def app_vars():
    save = load_save()
    return {
        "user_id": USER_ID,
        "gaia_id": "",
        "first_name": "Trainer",
        "user_email": "",
        "picture": {"data": {"url": "images/mogaprofile_200x218.jpg"}},
        "gsi_url": "http://127.0.0.1:%d/gsi" % int(os.environ.get("MG_PORT", "8000")),
        "app_url": "",
        "dest_url": "",
        "new_user": save is None,
        "user_gender": "",
        "user_locale": "en_US",
        "user_birthday": "",
        "access_token": "",
        "permissions": {"data": [{}]},
        # super_rig "a" shows the shop's Super Spin button next to Spin (PurchaseShopRIGMediator).
        "ab_test_group": {"intro_movie": "a", "super_rig": "a", "super_rig_text": "a"},
        "time_between_pvp_battles": 0,
        "realtime_pvp_potion_cap": "0",
        "realtime_pvp_min_level": "999",
        "realtime_pvp_inactivity_timeout": "0",
        "pvp_reset_cost": "0",
        "pvp_daily_max": "0",
        "mp_videoad_enable": False,
        "luck_chest_enable": False,
        "luck_chest_chance": 0,
    }


# ---------------------------------------------------------------- dispatch
def dispatch(method, args):
    fn = HANDLERS.get(method)
    if fn is None:
        return True, {}
    # GSIDataService.queue() inserts a JSON {gaia_id} blob as the first argument.
    if args and isinstance(args[0], str) and args[0].startswith("{"):
        args = args[1:]
    return fn(args)


def init_user(args):  # 6816
    cmd = int(args[0]) if args else 0
    if cmd == 1:  # get zodiacs + starter Moga
        return True, {"all_signs": gamedata.zodiac_signs(), "monsters": gamedata.starter_monsters()}
    if cmd == 2:  # create user: args = [cmd, json [zodiac, mogaId, name, email], json extras]
        zodiac, moga_id, name, _email = json.loads(args[1])
        save = gamedata.new_save(USER_ID, int(zodiac), int(moga_id), name)
        write_save(save)
        return True, {"events": {}}
    return True, {}


AUTO_STORE = True  # keep only the team at home: everything else goes to storage whenever the game loads


def get_user_data(args):  # 6800
    save = load_save()
    if save is None:
        return True, {}
    if AUTO_STORE:
        team = {int(u) for u in save.get("team", [])}
        for uid, m in save["monsters"].items():
            m["storage_state"] = 0 if int(uid) in team else 1
        write_save(save)
    return True, gamedata.user_data(save)


def get_world_data(args):  # 6801
    return True, gamedata.world_data()


def get_friends(args):  # 6806: Nova is your neighbour (Bonus Attacks need at least one)
    return True, {"friends": neighbours.friends()}


def get_user_prefs(args):  # 6808
    return True, [{"order_total_30_days": 0}]


EVOLUTION_POTION = 1576
EVOLUTIONS = {int(k): v for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data",
                                                                  "evolutions.json"), encoding="utf-8")).items()}


def fusion_recipes():
    # recipe id = the species it evolves from (FusionModel.setRecipes reads detail_bundle i/p/r)
    return {str(frm): {"detail_bundle": {"i": {str(frm): r["qty"]}, "p": {str(EVOLUTION_POTION): r["potions"]},
                                         "r": {"id": r["to"]}}} for frm, r in EVOLUTIONS.items()}


def fuse_moga(args):  # 6830: ["1"] -> recipes; [2, {"recipe_id", "monsters": [uids]}] -> evolve
    if len(args) < 2:
        return True, {"recipes": fusion_recipes()}
    req = json.loads(args[1]) if isinstance(args[1], str) else args[1]
    rid, uids = int(req["recipe_id"]), [str(u) for u in req.get("monsters", [])]
    r = EVOLUTIONS.get(rid)
    save = load_save()
    inv = save.setdefault("inventory", {})
    mons = [save["monsters"].get(u) for u in uids]
    if not r or len(uids) < r["qty"] or any(m is None or int(m["type"]) != rid for m in mons):
        return True, {"error": "Those Moga can't evolve with this recipe"}
    if inv.get(str(EVOLUTION_POTION), 0) < r["potions"]:
        return True, {"error": "Not enough Evolution Potions"}
    inv[str(EVOLUTION_POTION)] = inv[str(EVOLUTION_POTION)] - r["potions"]
    level = max(m["level"] for m in mons)
    was_on_team = [u for u in save["team"] if str(u) in uids]
    for u in uids:
        del save["monsters"][u]
    save["team"] = [u for u in save["team"] if str(u) not in uids]
    new_uid = save["next_moga_uid"]
    save["next_moga_uid"] += 1
    to = r["to"]
    name = moga.WIKI.get(to, {}).get("name") or moga.BLOG.get(to, {}).get("name") or ""
    save["monsters"][str(new_uid)] = {"uid": new_uid, "type": to, "name": name, "level": level,
                                      "xp": moga.xp_for_level(level), "hp": moga.props(to, level)["hp"]}
    if was_on_team or not save["team"]:
        save["team"].append(new_uid)
    save["team"] = save["team"][:3]
    write_save(save)
    inst = moga.instance(save["monsters"][str(new_uid)])
    # FuseMogaProcess does `reward.props = reward`, so the stats (zodiac_id, hp, ...) must sit at the top level too.
    reward = dict(inst.get("props", {}), **{k: v for k, v in inst.items() if k != "props"})
    return True, {"success": {"reward": reward}}


def get_collections(args):  # 6846
    return True, {"user_collection_inventory": {}}


# Sky Shop (Get Seed opens it). Prices in Moga Cash are guesses; the real list came from Gaia's servers.
# (store id, item id, how many per purchase, Moga Cash cost)
# One unit per listing: the shop screen has its own quantity picker and doesn't show bundle sizes.
SHOP = [(101, 6, 1, 2), (111, 4, 1, 5), (121, 54, 1, 2), (122, 58, 1, 4), (123, 60, 1, 8), (124, 62, 1, 12),
        (131, 64, 1, 3), (141, 2, 1, 3), (151, 1576, 1, 10),
        (161, 110, 1, 20), (162, 112, 1, 20),  # summons: Claus, Dexter (10 battles each)
        (171, spins.SPIN, 1, spins.COST[spins.SPIN]), (172, spins.SUPER_SPIN, 1, spins.COST[spins.SUPER_SPIN])] + \
       [(181 + i, sid, 1, spins.SET_COST) for i, sid in enumerate(spins.SET_IDS)] + \
       [(201 + i, sid, 10, 10 * spins.SET_COST) for i, sid in enumerate(spins.SET_IDS)]  # the 16 themed spins, x1 and x10
# StoreModel item types: 2 item, 4 Moga spin (RIG), 7 summon.
SPIN_ITEMS = {spins.SPIN, spins.SUPER_SPIN, *spins.SET_IDS}
SHOP_TYPE = {110: 7, 112: 7, **{i: 4 for i in SPIN_ITEMS}}


def get_store(args):  # 6803 -> {group: {storeId: StoreItemVO}}; the page's MOGA.addPayDescription hands it back
    items = {}
    for sid, iid, qty, cost in SHOP:
        kind = SHOP_TYPE.get(iid, 2)
        detail = {"amount": battle.SUMMON_ITEMS[iid][1]} if kind == 7 else {}  # summon length shown in the shop
        items[str(sid)] = {"id": sid, "item_id": iid, "item_type": kind, "basic_cost": 0, "premium_cost": cost,
                           "is_active": 1, "is_giftable": 0, "is_purchasable": 1, "settings_bundle": {},
                           "cost_text": "", "props": {"quantity": qty, "detail_bundle": detail}}
    return True, {"items": items}


def make_purchase(args):  # 6820: [{"id": storeId, "type", "quantity"}] -> {success: {quantity, cost}}
    req = json.loads(args[0]) if isinstance(args[0], str) else args[0]
    row = next((r for r in SHOP if r[0] == int(req["id"])), None)
    if not row:
        return True, {"error": "Not in the shop"}
    _sid, iid, qty, cost = row
    count = max(1, int(req.get("quantity", 1)))
    save = load_save()
    total = cost * count
    if save.get("premium_currency", 0) < total:
        return True, {"error": "Not enough Moga Cash"}
    save["premium_currency"] -= total
    if iid in SPIN_ITEMS:  # paid spins wait here until the client opens them (6815 "6")
        paid = save.setdefault("spins", {})
        paid[str(iid)] = paid.get(str(iid), 0) + qty * count
    else:
        inv = save.setdefault("inventory", {})
        inv[str(iid)] = inv.get(str(iid), 0) + qty * count
    write_save(save)
    return True, {"success": {"quantity": qty * count, "cost": total}}


def open_spin(save, item_id):
    """Open every paid spin of this item at once (a 10-spin pack is 10). All prizes go to the ranch; the
    client's prize screen shows one, so it gets the best (Galactic first, then rarest). None if none paid."""
    paid = save.get("spins", {})
    n = paid.get(str(item_id), 0)
    if n <= 0:
        return None
    paid[str(item_id)] = 0
    level = max([5] + [m["level"] for m in save["monsters"].values()])  # arrives at your best Moga's level
    won = []
    for _ in range(n):
        t = spins.roll(save, item_id, set(gamedata.DEX_SPECIES))
        uid = save["next_moga_uid"]
        save["next_moga_uid"] += 1
        m = {"uid": uid, "type": t, "name": spins._name(t), "level": level, "xp": moga.xp_for_level(level)}
        save["monsters"][str(uid)] = m
        if len(save["team"]) < 3:
            save["team"].append(uid)
        elif AUTO_STORE:
            m["storage_state"] = 1
        won.append(m)
    galactic = spins.galactic_of(item_id, set(gamedata.DEX_SPECIES))
    won.sort(key=lambda m: (m["type"] != galactic, -moga.species(m["type"])["rarity"]))  # best first, shown first
    if n > 1:
        moga_log = ", ".join(spins._name(m["type"]) for m in won)
        save.setdefault("spin_history", []).append({"item": int(item_id), "time": int(time.time()), "won": moga_log})
    return [moga.instance(m, save["team"].index(m["uid"]) + 1 if m["uid"] in save["team"] else 0) for m in won]

def items_txt():
    """data/en/items.txt with live spin odds and counters (served by server.py)."""
    return spins.items_txt(load_save(), set(gamedata.DEX_SPECIES))

def get_dex(args):  # 6804: no args = whole Dex; or a list of species ids (PartialDexSetupProcess)
    save = load_save()
    only = None
    if args:
        a = json.loads(args[0]) if isinstance(args[0], str) else args[0]
        if isinstance(a, list) and a:
            only = {int(x) for x in a if str(x).strip().isdigit()}
    return True, gamedata.dex_data(save, only)


def monster_action(args):  # 6805: {mogaId: {"actions": [{type, ...}]}}
    save = load_save()
    req = json.loads(args[0]) if args else {}
    success = {}
    for uid, body in req.items():
        m = save["monsters"].get(str(uid))
        if m is None:
            return True, {"errors": "No such Moga"}
        for act in body.get("actions", []):
            t = int(act.get("type", 0))
            if t == 1:  # use an item on a Moga: Blue Coffee, HP potions, Fizzy Cola
                ok, info = battle.apply_item(save, m, act.get("item_id", 4))
                if not ok:
                    return True, {"errors": info}
                success["1"] = "Recharged all slots and hp"
            elif t == 2:  # rename
                m["name"] = str(act.get("name", ""))[:20]
                success["2"] = {"item_remaining": int(save["inventory"].get("68", 0))}
            elif t == 3:  # nap
                m["nap_end_time"] = 1
                success["3"] = "ok"
            elif t == 4:  # awaken
                m.pop("nap_end_time", None)
                m.pop("hp", None)
                success["4"] = "ok"
            elif t == 5:  # storage
                m["storage_state"] = int(act.get("state", 0))
                success["5"] = "ok"
    write_save(save)
    return True, {"success": success}


TUTORIAL_FLAGS = {"16": "tut_2", "32": "tut_3"}  # nap, whistle


def user_action(args):  # 6815: {"1": harvest, "2": [team ids], "3": water, "4": [tutorial]}
    save = load_save()
    req = args[0] if args else {}
    if isinstance(req, str):
        req = json.loads(req)
    out = {}
    if "2" in req:
        save["team"] = [int(x) for x in req["2"] if str(x).strip()][:3]  # client MAX_TEAM_SIZE 3
        out["2"] = "ok"
    if "4" in req:
        for t in req["4"]:
            # Client sends bit flags (CompleteTutorialProcess) but reads names back (PlayerModel).
            name = TUTORIAL_FLAGS.get(str(t), str(t))
            save["completed_tutorials"][name] = 1
        out["4"] = "ok"
    if "6" in req:  # open a paid Spin: {success: {uid: Moga}} (PurchaseShopRIGProcess)
        prizes = open_spin(save, req["6"][0])
        if not prizes:
            return True, {"error": "No spin to open"}
        # {list: [Moga, ...], pity, descriptions}: the patched client (patches/src/PurchaseShopRIGProcess.as)
        # shows the prizes one screen at a time with the pity line, and refreshes the shop texts.
        dex = set(gamedata.DEX_SPECIES)
        galactic = spins.galactic_of(req["6"][0], dex)
        pity, texts = spins.live_info(save, req["6"][0], dex, any(p["monster_id"] == galactic for p in prizes))
        out["success"] = {"list": prizes, "pity": pity, "descriptions": texts}
    if "9" in req:  # summon used from the bag: text "<item><rounds><summon>" (UsePurrcenaryProcess regex)
        sid, info = battle.activate_summon(save, req["9"][0])
        if sid is None:
            return True, {"error": info}
        out["success"] = {"success": "Summon %d added %d battles to %d" % (sid, info, sid)}
    if "1" in req:  # harvest whistles: own tree, or [friendId] for Nova's -> {success: ["Harvested N whistles"]}
        if req["1"]:
            n = neighbours.harvest(save, req["1"][0])
        else:
            n = gamedata.harvest_tree(save)
        out["success"] = ["Harvested %d whistles" % n]
    if "3" in req:  # water the tree -> {success: {whistle_tree_count, whistle_tree_withers_on}}
        st = gamedata.water_tree(save)
        out["success"] = {k: st[k] for k in ("whistle_tree_count", "whistle_tree_withers_on")}
    if "8" in req:  # free Starseed every 8 hours (RecurringPrizeClaimProcess reads success: {itemId: {quantity}})
        now = int(time.time())
        rec = save.setdefault("recurring", {}).get("6", {})
        if now >= rec.get("next_grant_time", 0):
            save["recurring"]["6"] = {"last_granted_on": now, "next_grant_time": now + FREE_SEED_INTERVAL,
                                      "interval": FREE_SEED_INTERVAL}
            inv = save.setdefault("inventory", {})
            inv["6"] = inv.get("6", 0) + FREE_SEEDS
            out["success"] = {"6": {"quantity": FREE_SEEDS}}
        else:
            out["success"] = {}
    write_save(save)
    return True, out


FREE_SEED_INTERVAL = 8 * 3600  # the client's RecurringPrizeMediator uses 28800 s
FREE_SEEDS = 1


def daily_reward(args):  # 6819: `true` if already claimed today, else the reward
    save = load_save()
    if save is None:
        return True, True
    today = time.strftime("%Y-%m-%d")
    if save.get("daily_last") == today:
        return True, True
    yesterday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    streak = save.get("daily_streak", 0) + 1 if save.get("daily_last") == yesterday else 1
    # GUESS reward table: (item id, quantity) by streak day; 6 seed, 4 coffee, 2 whistle
    table = [("6", 3), ("4", 2), ("6", 5), ("2", 3), ("4", 3), ("6", 8), ("4", 5)]
    item, qty = table[min(streak, len(table)) - 1]
    save["inventory"][item] = int(save["inventory"].get(item, 0)) + qty
    save["daily_last"], save["daily_streak"] = today, streak
    write_save(save)
    return True, {"events": {}, "reward": {"id": int(item), "quantity": qty},
                  "consecutive_days": streak}


def get_quests(args):  # 6812 {"1": []}: quest list (QuestDataProcess reads .quests)
    save = load_save()
    out = quests.current(save)
    write_save(save)
    return True, {"quests": out}


def _route(start, goal):
    """Shortest path over the map graph (world.NEIGHBOURS), excluding the start."""
    from collections import deque
    prev = {start: None}
    q = deque([start])
    while q:
        n = q.popleft()
        if n == goal:
            break
        for m in sorted(world.NEIGHBOURS.get(n, ())):
            if m not in prev:
                prev[m] = n
                q.append(m)
    if goal not in prev:
        return [goal]
    path = []
    while goal is not None and goal != start:
        path.append(goal)
        goal = prev[goal]
    return path[::-1]


def travel(args):  # 6802: [location_id] -> {success: {location, route, events, battle?}}
    if len(args) > 1 and args[1]:  # [0, friendId]: visiting a neighbour's ranch (TravelToFriend)
        return True, neighbours.visit(args[1], load_save()) or {"error": "No such neighbour"}
    loc = int(args[0]) if args else 0
    save = load_save()
    here = save.get("current_location", 0)
    route = [] if loc == 0 else _route(here, loc)
    save["current_location"] = loc
    if loc and loc not in save.setdefault("location_log", []):
        save["location_log"].append(loc)
    quests.on_arrive(save, loc)
    q = quests.current(save)
    reply = {"events": {}, "location": {"id": loc}, "route": route, "quests": q}
    if loc == 0:  # GUESS: Moga rest at home, so going home heals the whole team
        for m in save["monsters"].values():
            m.pop("hp", None)
            m.pop("used", None)
    fight = battle.encounter_for_travel(save, loc)
    if fight:
        reply["estimates"] = fight.pop("estimates")
        reply["battle"] = fight
    write_save(save)
    return True, {"success": reply}


def release_moga(args):  # 6811: [mogaInstanceId] -> {success}; the client then reloads user data
    save = load_save()
    uid = str(args[0]) if args else ""
    if uid not in save["monsters"]:
        return True, {"error": "No such Moga"}
    if len(save["monsters"]) <= 1:
        return True, {"error": "You can't release your last Moga"}
    del save["monsters"][uid]
    save["team"] = [u for u in save["team"] if str(u) != uid]
    if not save["team"]:  # keep at least one Moga on the team
        save["team"] = [int(next(iter(save["monsters"])))]
    write_save(save)
    return True, {"success": True}


def handle_battle(args):  # 6810: [battle_id, command, json]
    save = load_save()
    out = battle.handle(save, args)
    write_save(save)
    return True, out


HANDLERS = {
    6802: travel,
    6810: handle_battle,
    6811: release_moga,
    6812: get_quests,
    6819: daily_reward,
    6805: monster_action,
    6815: user_action,
    6800: get_user_data,
    6801: get_world_data,
    6803: get_store,
    6820: make_purchase,
    6804: get_dex,
    6806: get_friends,
    6808: get_user_prefs,
    6816: init_user,
    6830: fuse_moga,
    6846: get_collections,
}
