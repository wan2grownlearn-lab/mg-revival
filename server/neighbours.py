"""Neighbours: Nova, the in-game guide, is your one neighbour.

The client has Nova built in (FriendsModel.NOVA_ID): she sits in the neighbour bar, you can visit her
ranch, and her Moga answer your Bonus Attack whistles. Her Moga below are a house choice (the real
list came from Gaia's servers and is lost).
"""
import re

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


def visit(friend_id):
    """6802 [0, friendId] reply (TravelToFriend): {success: {friend_detail: {ranch, user, decorations}}}."""
    if str(friend_id) != NOVA_ID:
        return None
    mons = [moga.instance(m, slot + 1 if slot < 3 else 0) for slot, m in enumerate(nova_moga())]
    ranch = {"monsters": mons, "whistle_tree_count": 0, "last_watered": 0, "whistle_tree_withers_on": 0,
             "last_harvested": 0, "next_harvestable": 0, "harvest_period": 3600}
    return {"success": {"friend_detail": {"ranch": ranch, "user": {"user_id": NOVA_ID}, "decorations": {}}}}
