"""Download wikitext + categories for every article on the Monster Galaxy wiki (MediaWiki API)."""
import json
import os
import time
import urllib.parse
import urllib.request

API = "https://monstergalaxy.fandom.com/api.php"
UA = "MogaLocalRevival/1.0 (personal offline project)"
HERE = os.path.dirname(os.path.abspath(__file__))


def get(params):
    params = dict(params, format="json", formatversion="2")
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


titles = [p["title"] for p in json.load(open(os.path.join(HERE, "allpages.json")))["query"]["allpages"]]
pages = {}
for i in range(0, len(titles), 50):
    batch = titles[i:i + 50]
    data = get({"action": "query", "prop": "revisions|categories", "rvprop": "content",
                "rvslots": "main", "cllimit": "max", "titles": "|".join(batch)})
    for p in data["query"]["pages"]:
        rev = p.get("revisions", [{}])[0]
        pages[p["title"]] = {
            "text": rev.get("slots", {}).get("main", {}).get("content", ""),
            "categories": [c["title"].split(":", 1)[1] for c in p.get("categories", [])],
        }
    print("fetched", len(pages))
    time.sleep(1)

with open(os.path.join(HERE, "pages.json"), "w", encoding="utf-8") as f:
    json.dump(pages, f, ensure_ascii=False, indent=0)
print("saved", len(pages))
