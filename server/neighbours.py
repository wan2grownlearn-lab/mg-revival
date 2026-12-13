"""Neighbours: Nova, the in-game guide, is your one neighbour.

The client has Nova built in (FriendsModel.NOVA_ID): she sits in the neighbour bar, you can visit her
ranch, and her Moga answer your Bonus Attack whistles. Her Moga below are a house choice (the real
list came from Gaia's servers and is lost).
"""
import re
import time

import moga

NOVA_ID = "100001591722543"
NOVA_UID_BASE = 990000  # Moga ids kept apart from yours and from wild ones (the client caches Moga by id)

# (species id, level). Her ranch shows them; a Bonus Attack calls one in at your Moga's level.
NOVA_MOGA = [(716, 45), (806, 45), (306, 38), (246, 34), (20, 32), (122, 28)]
# Ninetails, Kraken, Seraph, Lainedeer, Yoake, Creamaranian


def _name(t):
    name = moga.WIKI.get(t, {}).get("name") or moga.BLOG.get(t, {}).get("name") or ""
    return re.sub(r"\s*\(.*\)", "", name)


def nova_moga(level=None):
    """Nova's Moga as save-style dicts; `level` overrides each one's level (used for Bonus Attacks)."""
    return [{"uid": NOVA_UID_BASE + i, "type": t, "name": _name(t), "level": level or lv,
             "xp": moga.xp_for_level(level or lv)} for i, (t, lv) in enumerate(NOVA_MOGA, 1)]


def friends():
    """6806 reply body: {friendId: Friend fields} (gaia/moga/friendlist/model/Friend.as)."""
    return {NOVA_ID: {"user_id": NOVA_ID, "name": "Nova", "first_name": "Nova",
                      "monster_count": len(NOVA_MOGA), "picture": "images/blankProfileImage.png",
                      "whistle_count": 0, "avail_gifts": 0}}


NOVA_WHISTLES = 3      # her tree (always healthy in the client) can be picked once a day
NOVA_PERIOD = 24 * 3600


def _nova_ready(save):
    return int(time.time()) >= (save or {}).get("nova_harvested", 0) + NOVA_PERIOD


def harvest(save, friend_id):
    """Pick a neighbour's whistle tree. Returns the number of whistles."""
    if str(friend_id) != NOVA_ID or not _nova_ready(save):
        return 0
    save["nova_harvested"] = int(time.time())
    inv = save.setdefault("inventory", {})
    inv["2"] = int(inv.get("2", 0)) + NOVA_WHISTLES
    return NOVA_WHISTLES


def visit(friend_id, save=None):
    """6802 [0, friendId] reply (TravelToFriend): {success: {friend_detail: {ranch, user, decorations}}}."""
    if str(friend_id) != NOVA_ID:
        return None
    now = int(time.time())
    mons = [moga.instance(m, slot + 1 if slot < 3 else 0) for slot, m in enumerate(nova_moga())]
    ranch = {"monsters": mons, "whistle_tree_count": NOVA_WHISTLES if _nova_ready(save) else 0,
             "last_watered": now, "whistle_tree_withers_on": now + NOVA_PERIOD,
             "last_harvested": (save or {}).get("nova_harvested", 0), "next_harvestable": 0,
             "harvest_period": NOVA_PERIOD}
    return {"success": {"friend_detail": {"ranch": ranch, "user": {"user_id": NOVA_ID}, "decorations": {}}}}
