"""Download every post from the Monster Galaxy Database blog (Blogger JSON feed) to posts.json."""
import json
import os
import time
import urllib.request

FEED = "https://monstergalaxydatabase.blogspot.com/feeds/posts/default?alt=json&max-results=150&start-index=%d"
UA = "MogaLocalRevival/1.0 (personal offline project)"
HERE = os.path.dirname(os.path.abspath(__file__))

posts, start = [], 1
while True:
    req = urllib.request.Request(FEED % start, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        feed = json.load(r)["feed"]
    entries = feed.get("entry", [])
    for e in entries:
        posts.append({
            "title": e["title"]["$t"],
            "labels": [c["term"] for c in e.get("category", [])],
            "url": next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), ""),
            "published": e["published"]["$t"],
            "html": e.get("content", {}).get("$t", ""),
        })
    print("fetched", len(posts))
    if not entries:
        break
    start += len(entries)
    time.sleep(1)

json.dump(posts, open(os.path.join(HERE, "posts.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("saved", len(posts))
