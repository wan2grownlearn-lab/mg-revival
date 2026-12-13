"""Download quest and region data from the monstergalaxy.cc fan wiki -> wiki/mgcc/*.json.

That site is a fan REWORK: it has the original quests (ids match the client's quests.xml) plus its own
new content. This only stores what it says; build steps decide what matches the original client.
"""
import html, json, os, re, time, urllib.request

BASE = "https://monstergalaxy.cc"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mgcc")
os.makedirs(OUT, exist_ok=True)


def get(path):
    r = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0 (personal preservation script)"})
    time.sleep(0.3)
    return urllib.request.urlopen(r, timeout=30).read().decode("utf-8")


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def main_of(h):
    return h[h.find("<main"):h.find("</main>")]


def quest(qid):
    m = main_of(get(f"/wiki/quests/{qid}"))
    q = {"id": qid, "name": text(re.search(r"<h1>(.*?)</h1>", m).group(1))}
    for k, v in re.findall(r"<small>(.*?)</small><b>(.*?)</b></div>", m, re.S):
        k = k.lower()
        if k == "starts":
            q["after"] = [int(x) for x in re.findall(r'/wiki/quests/(\d+)', v)]
            q["starts"] = text(v)
        elif k == "reward":
            q["reward"] = [(text(a), int(n)) for a, n in re.findall(r'<a class="il"[^>]*>(.*?)</a>\s*<span class="qty">x(\d+)</span>', v)]
        else:
            q[k.replace(" ", "_")] = text(v)
    sec = dict((i, b) for i, b in re.findall(r'<h2 id="([\w-]+)">.*?</h2>(.*?)(?=<h2|$)', m, re.S))
    if "what-to-do" in sec:
        q["steps"] = [text(li) for li in re.findall(r"<li>(.*?)</li>", sec["what-to-do"], re.S)]
        q["places"] = [text(b) for b in re.findall(r"<b>(.*?)</b>", sec["what-to-do"])]
        q["mogas"] = sorted(set(re.findall(r'/wiki/mogas/([\w-]+)', sec["what-to-do"])))
    if "opens" in sec:
        q["opens"] = [text(b) for b in re.findall(r"<b>(.*?)</b>", sec["opens"])]
    if "next" in sec:
        q["next"] = [int(x) for x in re.findall(r'/wiki/quests/(\d+)', sec["next"])]
    q["kind"] = q.get("kind", "")
    return q


def region(slug):
    m = main_of(get(f"/wiki/regions/{slug}"))
    locs = []
    for a in re.findall(r"<article.*?</article>", m, re.S):
        name = text(re.search(r"<h\d[^>]*>(.*?)</h\d>", a, re.S).group(1))
        lv = re.search(r"Lv (\d+)", a)
        locs.append({"name": name, "level": int(lv.group(1)) if lv else None,
                     "kind": (re.findall(r">(Wild|Gate|Place)<", a) or [""])[0],
                     "mogas": re.findall(r'/wiki/mogas/([\w-]+)', a)})
    return locs


if __name__ == "__main__":
    lst = get("/wiki/quests")
    ids = sorted(set(int(x) for x in re.findall(r'/wiki/quests/(\d+)"', lst)))
    # Main story table, in the site's order (each quest starts after the one before it).
    ms = lst[lst.find('id="main-story"'):lst.find('id="side-quests"')]
    json.dump([int(x) for x in re.findall(r'/wiki/quests/(\d+)"', ms)],
              open(os.path.join(OUT, "main_story.json"), "w"))
    print(len(ids), "quests")
    qs = []
    if os.environ.get("MGCC_LIST_ONLY"):
        raise SystemExit
    for i in ids:
        try:
            qs.append(quest(i))
        except Exception as e:
            print("quest", i, e)
    json.dump(qs, open(os.path.join(OUT, "quests.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    regs = {s: region(s) for s in ["sunshire", "spiral-cave", "pueblonia", "tower-citadel"]}
    json.dump(regs, open(os.path.join(OUT, "regions.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print({k: len(v) for k, v in regs.items()})
