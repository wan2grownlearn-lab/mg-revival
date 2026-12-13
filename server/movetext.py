"""Fill in missing move texts.

The client only builds a move when data/attacks.txt's TEXT name has an entry in data/en/attacks.txt (and its
ANIM is in data/anims.txt). Some late moves, such as Archaeon's Petrifying Reach (4832), have no text entry.
A Moga with one of them crashes the battle screen while it labels the attack buttons, and every queued battle
action after that (a summon, for example) then waits forever. So the served data/en/attacks.txt gets a plain
entry for every move name that lacks one.
"""
import os
import re

GAME_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "monster galaxy complete assets", "completo", "data")
ATTACKS = os.path.join(GAME_DATA, "attacks.txt")
LANGUAGE = os.path.join(GAME_DATA, "en", "attacks.txt")

_CACHE = {}


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _moves():
    """(name, is_buff) for every move in data/attacks.txt, in file order, one per name."""
    seen, out = set(), []
    for block in re.split(r"^\s*\[ATTACK - \d+\]", _read(ATTACKS), flags=re.M)[1:]:
        text = re.search(r"^\s*TEXT\s+(.+?)\s*$", block, re.M)
        if not text or text.group(1) in seen or "\t" in text.group(1):  # one game line is malformed
            continue
        seen.add(text.group(1))
        out.append((text.group(1), bool(re.search(r"^\s*BUFF\s", block, re.M))))
    return out


def missing():
    """Move names that have no entry in data/en/attacks.txt."""
    have = set(re.findall(r"^\s*\[ATTACK - (.+?)\]\s*$", _read(LANGUAGE), re.M))
    return [(n, buff) for n, buff in _moves() if n not in have]


def attacks_txt():
    """data/en/attacks.txt plus generated entries for the moves it lacks."""
    key = (os.path.getmtime(ATTACKS), os.path.getmtime(LANGUAGE))
    if _CACHE.get("key") != key:
        extra = ["", "# Added by the local server: moves the original file has no text for.", ""]
        for name, buff in missing():
            extra.append("[ATTACK - %s]" % name)
            if buff:
                extra += ["\tDESCRIPTION\t\tA helpful effect for your Moga.",
                          "\tCAST\t\t\t$agent applied {$BLUE %s}." % name,
                          "\tMISS\t\t\t$agent tried to apply {$BLUE %s} but failed." % name]
            else:
                extra += ["\tDESCRIPTION\t\tA magical attack that varies in damage depending on your enemy's zodiac sign.",
                          "\tDAMAGE\t\t\t$agent unleashes %s! $target takes {$RED $x damage}." % name,
                          "\tMISS\t\t\t$agent tried to use %s but missed." % name]
            extra.append("")
        _CACHE.update(key=key, text=_read(LANGUAGE).rstrip("\n") + "\n" + "\n".join(extra))
    return _CACHE["text"]
