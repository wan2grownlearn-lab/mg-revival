"""Attack catalog read from the client's own data files (data/attacks.txt,
data/anims.txt, data/en/buffs.xml). Which Moga gets which move, damage,
accuracy and use counts are GUESSES.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "monster galaxy complete assets", "completo", "data")

# element as the client computes it from a zodiac id: (id >> 1) % 4
ELEMENT_ANIM = {1: "FIRE", 2: "EARTH", 3: "AIR", 0: "WATER"}

BUFF_ICON = {  # buff name -> IconService.buffIconMap id
    "Confuse": 13, "Disease": 26, "Poison": 15, "Cripple": 19, "Vulnerability": 9,
    "Weakness": 3, "Zodiac Vulnerability": 24, "Zodiac Weakness": 22, "Clumsy": 5,
    "Vampire Embrace": 21, "Life Tap": 27, "Slow": 19, "Blind": 1, "Deaden": 7,
    "Time Warp": 11, "Shield of Thorns": 18, "Healing Shield": 12, "Poison Trap": 16,
    "Stoneskin": 10, "Armor": 10, "Strength": 4, "Zodiac Armor": 25, "Zodiac Strength": 23,
    "Fast Feet": 6, "Swiftness": 20, "Deadeye": 8, "Precision": 2, "Regenerate": 17,
    "Regrowth": 28,
}
ATTACK_TO_BUFF_NAME = {"Happy Feet": "Fast Feet"}


def _blocks(path, tag):
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    out = {}
    for key, body in re.findall(r"\[%s - ([^\]]+)\]\s*\n((?:[ \t]+[^\n]*\n?)+)" % tag, text):
        d = {}
        for line in body.splitlines():
            line = line.split("#")[0].strip()
            if not line:
                continue
            parts = re.split(r"\s+", line, maxsplit=1)
            d[parts[0]] = parts[1].strip() if len(parts) > 1 else ""
        out[key.strip()] = d
    return out


def _load():
    raw = _blocks(os.path.join(DATA, "attacks.txt"), "ATTACK")
    with open(os.path.join(DATA, "en", "buffs.xml"), encoding="utf-8-sig") as f:
        bx = f.read()
    buff_ids = {name.strip(): int(i) for i, name in
                re.findall(r'<buff id="(\d+)">.*?<name>([^<]+)</name>', bx, re.S)}
    physical, zodiac, buffs = [], {e: [] for e in ELEMENT_ANIM.values()}, []
    for k, d in raw.items():
        aid = int(k)
        name, level, anim = d.get("TEXT", ""), int(d.get("LEVEL", "1") or 1), d.get("ANIM", "")
        if "BUFF" in d:
            bname = ATTACK_TO_BUFF_NAME.get(name, name)
            buffs.append({"id": aid, "name": name, "level": level, "kind": d["BUFF"],
                          "buff_id": buff_ids.get(f"{bname} {level}", 0),
                          "icon": BUFF_ICON.get(bname, 0)})
        elif aid <= 48:
            physical.append({"id": aid, "name": name, "level": level})
        else:
            for el in zodiac:
                if anim.upper().startswith(el):
                    zodiac[el].append({"id": aid, "name": name, "level": level})
                    break
    return physical, zodiac, buffs


PHYSICAL, ZODIAC, BUFFS = _load()


def _pick(items, type_id, salt):
    names = sorted({i["name"] for i in items})
    if not names:
        return []
    h = int(hashlib.md5(f"{type_id}:{salt}".encode()).hexdigest(), 16)
    name = names[h % len(names)]
    return sorted((i for i in items if i["name"] == name), key=lambda i: i["level"])


def _at_level(options, moga_level, max_tier):
    tier = min(max_tier, 1 + moga_level // 10)
    best = options[0]
    for o in options:
        if o["level"] <= tier:
            best = o
    return best


# Move names per Moga from the Monster Galaxy Database blog (data/blog_moga.json).
BLOG = {int(k): v for k, v in json.load(open(os.path.join(HERE, "data", "blog_moga.json"), encoding="utf-8")).items()}
ALL_DAMAGE = PHYSICAL + [a for lst in ZODIAC.values() for a in lst]
UPGRADE_LEVEL = 15  # GUESS: level at which a Moga switches to its upgraded attacks


def _named(pool, name):
    k = re.sub(r"[^a-z]", "", (name or "").lower())
    return sorted((a for a in pool if re.sub(r"[^a-z]", "", a["name"].lower()) == k), key=lambda a: a["level"])


def moves(type_id, zodiac_id, moga_level):
    """The three move slots for a Moga: physical, zodiac, buff/debuff.
    Real move names from the blog where known; otherwise a stable pick from the game's move list."""
    b = BLOG.get(int(type_id), {})
    up = moga_level >= UPGRADE_LEVEL
    phys_opts = (up and _named(ALL_DAMAGE, b.get("physical_up"))) or _named(ALL_DAMAGE, b.get("physical"))         or _pick(PHYSICAL, type_id, "p")
    zod_list = ZODIAC[ELEMENT_ANIM[(int(zodiac_id) >> 1) % 4]]
    zod_opts = (up and _named(ALL_DAMAGE, b.get("zodiac_move_up"))) or _named(ALL_DAMAGE, b.get("zodiac_move"))         or _pick(zod_list, type_id, "z")
    buf_opts = _named(BUFFS, b.get("special")) or _named(BUFFS, b.get("other")) or _pick(BUFFS, type_id, "b")
    phys = _at_level(phys_opts, moga_level, 3)
    zod = _at_level(zod_opts, moga_level, 3)
    buf = _at_level(buf_opts, moga_level, 6)
    return phys, zod, buf


def slot_contents(type_id, zodiac_id, moga_level, used=None):
    used = used or {}
    phys, zod, buf = moves(type_id, zodiac_id, moga_level)
    out = {}
    out["1"] = _slot(phys["id"], 99, used, {
        "zodiac_id": 0, "damage": 6 + phys["level"], "accuracy": 0.95,  # house rule: power 7/8/9
        "equip_type": 1, "equip_sub_type": 1, "detail_bundle": {}})
    out["2"] = _slot(zod["id"], 5, used, {
        "zodiac_id": int(zodiac_id), "damage": 8 + 2 * zod["level"], "accuracy": 0.85,  # power 10/12/14
        "equip_type": 1, "equip_sub_type": 2, "detail_bundle": {}})
    out["3"] = _slot(buf["id"], 3, used, {
        "zodiac_id": 0, "damage": 0, "accuracy": 0.8,
        "equip_type": 3 if buf["kind"] == "buff" else 4, "equip_sub_type": 0,
        "detail_bundle": {"mod": buf["buff_id"], "mod_chance": 1,
                          "mod_props": {"icon_id": buf["icon"]}}})
    return out


def _slot(aid, max_uses, used, props):
    props = dict(props, quantity=max_uses)
    return {"id": str(aid), "quantity": max(0, max_uses - int(used.get(str(aid), 0))), "props": props}
