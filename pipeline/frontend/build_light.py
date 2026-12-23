#!/usr/bin/env python3
"""Small derived files the page loads instead of the big ones. Called by build.py; output is deterministic.

  fonts/g/<stack>-<start>.txt      one glyph range each (base64 PBF), fetched when a label first needs it
  data/geo/_idx_core.json          the search index without single vineyards, columnar
  data/geo/_idx_fine.json          the rest (crus, Rieden, Einzellagen), columnar
  data/geo/_climate.json           per appellation: climate normals and the year-to-year spread (climate twins)
"""
import json
import math
import statistics
from pathlib import Path


def put(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text(encoding="utf-8") != text:
        p.write_text(text, encoding="utf-8")


def dump(o):
    return json.dumps(o, separators=(",", ":"), ensure_ascii=False)


def columnar(rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    return {"n": len(rows), "c": {k: [r.get(k) for r in rows] for k in keys}}


def spread(rec):
    """detrended year-to-year standard deviation of growing-season temperature, and of log growing-season rain"""
    def sd(v):
        pts = [(i, x) for i, x in enumerate(v) if x is not None]
        if len(pts) < 30:
            return None
        mx = statistics.fmean(i for i, _ in pts); my = statistics.fmean(x for _, x in pts)
        b = sum((i - mx) * (x - my) for i, x in pts) / sum((i - mx) ** 2 for i, _ in pts)
        return statistics.pstdev([x - my - b * (i - mx) for i, x in pts])
    t = sd(rec.get("gst") or [])
    r = sd([None if x is None else math.log(x + 40) for x in rec.get("gsp") or []])
    return t, r


def daily(site: Path):
    """data/daily/<month>.json: a place for each day of the year, one with a photograph and a story, spread over countries"""
    import hashlib
    from collections import defaultdict
    pool = defaultdict(list)
    for f in sorted((site / "data" / "content").glob("[a-z][a-z].json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        pf = site / "data" / "photos" / f.name
        ph = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {}
        for i, p in c["profiles"].items():
            note = (p.get("nerd_note") or "").replace("*", "")
            if ph.get(i) and 60 <= len(note) <= 420:
                pool[f.stem].append({"id": i, "n": p["name"], "cn": c["country"]["name"], "img": ph[i][0].get("thumb_small") or ph[i][0]["thumb"], "t": note})
    h = lambda x: hashlib.sha1(x["id"].encode()).hexdigest()
    for v in pool.values():
        v.sort(key=h)
    total = sum(map(len, pool.values()))
    if total < 100:
        return 0
    # each country's places at even steps through the year, big countries more often
    seq = sorted((((k + .5) / len(v), iso, x) for iso, v in pool.items() for k, x in enumerate(v)), key=lambda q: (q[0], h(q[2])))
    seq = [x for _, _, x in seq]
    k = 0
    for m, n in enumerate((31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31), 1):
        put(site / "data" / "daily" / f"{m}.json", dump([seq[int((k + d) * len(seq) / 366) % len(seq)] if len(seq) >= 366 else seq[(k + d) % len(seq)] for d in range(n)]))
        k += n
    return total


def write(site: Path, glyphs):
    print("places with a photograph and a story:", daily(site))
    for stack, ranges in glyphs.items():
        for rng, b64 in ranges.items():
            put(site / "fonts" / "g" / f"{stack}-{rng.split('-')[0]}.txt", b64)
    geo = site / "data" / "geo"
    if (geo / "_index.json").exists():
        ix = json.loads((geo / "_index.json").read_text(encoding="utf-8"))
        put(geo / "_idx_core.json", dump(columnar([a for a in ix if not a.get("fine")])))
        put(geo / "_idx_fine.json", dump(columnar([a for a in ix if a.get("fine")])))
    vint, rows = {}, []
    for f in sorted((site / "data" / "vintage").glob("[a-z][a-z].json")):
        vint.update(json.loads(f.read_text(encoding="utf-8")))
    for f in sorted((site / "data" / "tiles" / "props").glob("app-*.json")):
        for a in json.loads(f.read_text(encoding="utf-8")):
            c = a.get("clim") or {}
            if any(c.get(k) is None for k in ("gst", "gsp", "prec", "dtr", "mjt")) or not a.get("lp"):
                continue
            t, r = spread(vint.get(a["id"]) or {})
            rows.append({"id": a["id"], "name": a["name"], "country": a["country"], "lp": [round(x, 2) for x in a["lp"]],
                         "prof": a.get("prof") or 0, "gst": c["gst"], "gsp": c["gsp"], "prec": c["prec"], "dtr": c["dtr"],
                         "mjt": c["mjt"], "elev": c.get("elev"), "er": (c["elev_max"] - c["elev_min"]) if c.get("elev_max") is not None and c.get("elev_min") is not None else None, "st": t and round(t, 2), "sr": r and round(r, 2)})
    if rows:
        put(geo / "_climate.json", dump(columnar(rows)))
    return len(rows)
