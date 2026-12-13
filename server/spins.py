"""Moga Spins: the shop's Spin tab.

Sixteen themed spin sets (client items 10003-10033, each with its own artwork), 15 Moga Cash a spin, as in
the original shop. Each set has five named prize Moga from the client's own promo text (misc.txt
RIG_PROMO_n), the first being its Galactic. Every other spin gives a random Common-Rare Moga.
Prize Moga are matched by name against the client's monsters.xml.
Odds and the 75-spin guarantee follow a recording of the original Spin tab; the counter is per set and
resets when you get that set's Galactic.

The shop's big Spin / Super Spin buttons (items 1578 / 1582) spin Claws of Rage, the set their promo text
names (Coralanthus). Super Spin, 50 Moga Cash, only gives that set's five named Moga, with better odds.
"""
import os
import random
import re

import moga

GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "monster galaxy complete assets",
                    "completo")
ITEMS_TXT = os.path.join(GAME, "data", "en", "items.txt")
MISC_TXT = os.path.join(GAME, "data", "en", "misc.txt")

SET_IDS = list(range(10003, 10034, 2))   # StoreRIGEnum: 10003 -> set 1 ... 10033 -> set 16
SPIN, SUPER_SPIN = 1578, 1582            # ItemEnum.STORE_RIG / STORE_SUPER_RIG
BUTTON_SET = 10031                       # Claws of Rage
COST = {SPIN: 15, SUPER_SPIN: 50}        # the client's own prices (PurchaseShop(Super)RIGCommand.COST)
SET_COST = 15
PITY = 75
ODDS = [0.1, 1.5, 4.0, 7.5, 10.0]        # % for the five named Moga, Galactic first
SUPER_ODDS = [5.0, 15.0, 25.0, 25.0, 30.0]
COMMON_TO_RARE = (2, 3, 4)


def _norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


MONSTERS_XML = os.path.join(GAME, "data", "en", "monsters.xml")


def _by_name():
    """Normalised name -> species id, from the client's own monsters.xml (it has the late Moga the wiki lacks)."""
    out = {}
    for tag in re.findall(r"<monster [^>]*>", open(MONSTERS_XML, encoding="utf-8-sig").read()):
        i, n = re.search(r'id="(\d+)"', tag), re.search(r'name="([^"]*)"', tag)
        if i and n:
            out.setdefault(_norm(n.group(1)), int(i.group(1)))
    return out


_ALIASES = {"crachet": "cratchet"}  # spelled differently in the promo text


def _sets():
    """{set item id: [(species id, place in the promo list)]}; place 0 is the set's Galactic."""
    text = open(MISC_TXT, encoding="utf-8-sig").read()
    names = _by_name()
    out = {}
    for n, sid in enumerate(SET_IDS, 1):
        m = re.search(r"^\s*RIG_PROMO_%d\s+.*?Possible Prizes Include:\s*(.*?)\s+and\s+(?:more|dozens)" % n, text, re.M)
        out[sid] = []
        for place, nm in enumerate(m.group(1).split(",") if m else []):
            key = _norm(nm)
            t = names.get(_ALIASES.get(key, key))
            if t:
                out[sid].append((t, place))
    return out


_POOL = {}


def prize_pool(dex):
    """dex = species the Dex can show (a prize without pictures would break the prize screen)."""
    key = frozenset(dex)
    if key not in _POOL:
        sets = {sid: [(t, p) for t, p in ids if t in dex] for sid, ids in _sets().items()}
        common = sorted(t for t in dex if moga.species(t)["rarity"] in COMMON_TO_RARE)
        _POOL[key] = (sets, common)
    return _POOL[key]


def _set_of(item_id):
    return BUTTON_SET if int(item_id) in (SPIN, SUPER_SPIN) else int(item_id)


def _odds(named, super_spin):
    """[(species, %)] for a set's named Moga. Super Spin shares 100% among the named Moga only."""
    odds = [(t, (SUPER_ODDS if super_spin else ODDS)[p]) for t, p in named]
    if super_spin and odds:
        total = sum(pct for _, pct in odds)
        odds = [(t, pct * 100 / total) for t, pct in odds]
    return odds


def _galactic(named):
    return next((t for t, p in named if p == 0), None)


def galactic_of(item_id, dex):
    return _galactic(prize_pool(dex)[0].get(_set_of(item_id), []))


def roll(save, item_id, dex):
    """One spin: returns a species id and updates the set's guarantee counter in the save."""
    sets, common = prize_pool(dex)
    sid = _set_of(item_id)
    named = sets.get(sid, [])
    counts = save.setdefault("spin_counts", {})
    done = counts.get(str(sid), 0) + 1
    galactic = _galactic(named)
    t = galactic if galactic and done >= PITY else None
    if t is None:
        r = random.uniform(0, 100)
        for species, pct in _odds(named, int(item_id) == SUPER_SPIN):
            if r < pct:
                t = species
                break
            r -= pct
    if t is None:
        t = random.choice(common)
    counts[str(sid)] = 0 if t == galactic else done
    return t

_NAMES = {}


def _name(t):
    """A Moga's name as the client shows it (monsters.xml)."""
    if not _NAMES:
        for tag in re.findall(r"<monster [^>]*>", open(MONSTERS_XML, encoding="utf-8-sig").read()):
            i, n = re.search(r'id="(\d+)"', tag), re.search(r'name="([^"]*)"', tag)
            if i and n:
                _NAMES.setdefault(int(i.group(1)), n.group(1))
    return _NAMES.get(int(t)) or str(t)


def _describe(sid, named, spins_done, super_spin=False, ten_tile=True):
    def pct(v):
        return ("%.2f" % v).rstrip("0").rstrip(".")
    odds = _odds(named, super_spin)
    parts = ["%s %s%%" % (_name(t), pct(p)) for t, p in odds]
    rest = 100 - sum(p for _, p in odds)
    if rest > 0.001:
        parts.append("Random Moga (Common-Rare) %s%%" % pct(rest))
    guarantee = " Galactic guaranteed within %d spins; resets on Galactic. Your spins: %d/%d." % (
        PITY, spins_done, PITY) if _galactic(named) else ""
    ten = "" if not ten_tile else " The %d MC tile spins 10 at once (you see the best; all go to your ranch)." % (
        10 * SET_COST)
    return "Prizes: " + ", ".join(parts) + "." + guarantee + ten

def description(save, item_id, dex):
    """The shop text for one spin item, with the current counter."""
    sets, _ = prize_pool(dex)
    sid = _set_of(item_id)
    done = (save or {}).get("spin_counts", {}).get(str(sid), 0)
    if int(item_id) in (SPIN, SUPER_SPIN):
        return _describe(sid, sets.get(sid, []), done, int(item_id) == SUPER_SPIN, ten_tile=False)
    return _describe(sid, sets.get(sid, []), done)


def live_info(save, item_id, dex, got_galactic):
    """Sent with every spin result: the pity line for the prize screen, and fresh shop texts for every item
    sharing this set's counter (the client read items.txt once at start)."""
    sets, _ = prize_pool(dex)
    sid = _set_of(item_id)
    texts = {str(i): description(save, i, dex) for i in ([sid] + ([SPIN, SUPER_SPIN] if sid == BUTTON_SET else []))}
    if not _galactic(sets.get(sid, [])):
        return "", texts
    done = (save or {}).get("spin_counts", {}).get(str(sid), 0)
    pity = "Galactic pity: %d/%d" % (done, PITY)
    if got_galactic:
        pity += " (you got the Galactic, so it starts again)"
    return pity, texts


def items_txt(save, dex):
    """The client's items.txt with live odds and counters in the spin descriptions, plus entries for the
    shop's Spin / Super Spin buttons (1578 / 1582), which the original file lacks."""
    text = open(ITEMS_TXT, encoding="utf-8-sig").read()

    def desc(m):
        new = description(save, int(m.group(1)), dex)
        return m.group(0)[:m.start(2) - m.start(0)] + new + m.group(0)[m.end(2) - m.start(0):]

    ids = "|".join(str(s) for s in SET_IDS)
    text = re.sub(r"\[ITEM - (%s)\]\s*\n\s*NAME[^\n]*\n\s*DESCRIPTION\s+([^\n]*)" % ids, desc, text)
    for item, name in ((SPIN, "Claws of Rage Spin"), (SUPER_SPIN, "Claws of Rage Super Spin")):
        text += ("\n[ITEM - %d]\n\tNAME\t\t\t%s\n\tDESCRIPTION\t\t%s\n\tICON\t\t\tassets/items/rig15.swf\n"
                 "\tINVENTORY\t\t{\"scale\":1}\n\tUSEABLE\t\t\tNO\n\tCONTEXT\t\t\trig\n\tCATEGORY\t\trig\n"
                 "\tTYPE\t\t\trig\n\tRELEASE\t\t\t01/01/2012\n" % (item, name, description(save, item, dex)))
    return text