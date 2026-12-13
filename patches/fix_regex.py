"""Rewrite regex features Ruffle can't handle (\\R, possessive quantifiers) in decompiled AS3."""
import re
import sys

for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        s = f.read()
    s = s.replace(r"/\R/", r"/\r\n|\r|\n/")
    # Possessive quantifiers inside regex: X*+  X++  X?+  ->  X*  X+  X?
    s = re.sub(r"(\\[sSdDwW]|\.|\))([*+?])\+", r"\1\2", s)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    print("patched", path)
