"""Main-story quest line.

Quest data: data/quests.json (built by blog/build_quests.py from the client's quests.xml
plus the Monster Galaxy Database blog's requirements and rewards).

Chain order: the monstergalaxy.cc main-story list (data/main_story.json, from wiki/fetch_mgcc.py),
keeping quests the client has and whose stops exist on our maps (the late Spiral Cave stops such as
Blackglow are not in our map files). Without that file: stops' distance from home (old GUESS).
One quest is active at a time. Visit quests complete on arrival; defeat / capture / battle quests
progress in battles.
"""
import json
import os

import world

HERE = os.path.dirname(os.path.abspath(__file__))
Q = json.load(open(os.path.join(HERE, "data", "quests.json"), encoding="utf-8"))
HUNT, ITEM, VISIT, CAPTURE, BATTLE = 1, 2, 3, 4, 5


def _where(q):
    if q["type"] in (VISIT, BATTLE):
        return list(q["goals"].values())[0][0]
    return q["locations"][0] if q["locations"] else None


def _playable(q):
    if q.get("missing_stop"):
        return False
    locs = [l for v in q["goals"].values() if isinstance(v, list) for l in v] + list(q["locations"])
    return all(l in world.DEPTH for l in locs)


_MAIN = os.path.join(HERE, "data", "main_story.json")
if os.path.exists(_MAIN):
    CHAIN = [str(i) for i in json.load(open(_MAIN)) if str(i) in Q and _playable(Q[str(i)])]
else:
    CHAIN = [qid for _, _, qid in sorted(
        (world.DEPTH[_where(q)], int(qid), qid) for qid, q in Q.items()
        if int(qid) < 100 and _where(q) in world.DEPTH)]


def _state(save):
    return save.setdefault("quest", {"index": 0, "accepted": False, "progress": {}, "pending_complete": None})


def _entry(qid, accepted, progress=None, is_complete=False, done=False):
    q = Q[qid]
    return {
        "props": {"id": int(qid), "quest_type": q["type"], "requirements_bundle": {},
                  "reward_bundle": q["reward"], "detail_bundle": q["goals"], "metadata_bundle": {}},
        "accepted": accepted, "is_complete": is_complete, "has_been_completed": done,
        "progress_bundle": progress or {},
    }


def current(save):
    """Quest entries to send to the client. Changes the save: a quest shown as new becomes
    accepted, and a completed quest is shown once and then the next one starts."""
    st = _state(save)
    out = {}
    if st["pending_complete"]:
        qid = st["pending_complete"]
        out[qid] = _entry(qid, True, st["progress"], is_complete=True)
        st["pending_complete"] = None
        st["index"] += 1
        st["accepted"] = False
        st["progress"] = {}
    if st["index"] < len(CHAIN):
        qid = CHAIN[st["index"]]
        if qid not in out:
            out[qid] = _entry(qid, st["accepted"], st["progress"])
            st["accepted"] = True
    return out


def _grant(save, reward):
    for iid, n in reward.get("i", {}).items():
        save["inventory"][iid] = save["inventory"].get(iid, 0) + int(n)
    # "c" is Moga Cash, the premium currency the shop spends.
    save["premium_currency"] = save.get("premium_currency", 0) + int(reward.get("c", 0))


def on_arrive(save, loc):
    """Travel hook: completes an active visit quest whose goal is this location."""
    st = _state(save)
    if st["pending_complete"] or st["index"] >= len(CHAIN):
        return
    qid = CHAIN[st["index"]]
    q = Q[qid]
    if q["type"] == VISIT and any(loc in locs for locs in q["goals"].values()):
        st["progress"] = {str(world.ZONE_OF[loc]): [loc]}
        st["pending_complete"] = qid
        _grant(save, q["reward"])


def _progress_count(save, qid, mid):
    st = _state(save)
    prog = st["progress"]
    prog[str(mid)] = prog.get(str(mid), 0) + 1
    goals = Q[qid]["goals"]
    if all(prog.get(k, 0) >= int(v) for k, v in goals.items()):
        st["pending_complete"] = qid
        _grant(save, Q[qid]["reward"])


def _active(save):
    st = _state(save)
    if st["pending_complete"] or st["index"] >= len(CHAIN):
        return None
    return CHAIN[st["index"]]


def on_battle_won(save, loc, wild_type):
    """Defeat quests (count kills) and battle-at-location quests."""
    qid = _active(save)
    if not qid:
        return
    q = Q[qid]
    if q["type"] == HUNT and str(wild_type) in q["goals"]:
        _progress_count(save, qid, wild_type)
    elif q["type"] == BATTLE and any(loc in locs for locs in q["goals"].values()):
        _state(save)["progress"] = {str(world.ZONE_OF[loc]): [loc]}
        _state(save)["pending_complete"] = qid
        _grant(save, q["reward"])


def on_capture(save, wild_type):
    qid = _active(save)
    if qid and Q[qid]["type"] == CAPTURE and str(wild_type) in Q[qid]["goals"]:
        _progress_count(save, qid, wild_type)
