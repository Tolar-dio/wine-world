"""data/geo/_rank.json: what leads at each zoom, so the map shows one level of the wine hierarchy at a time.

  dup   appellations drawn on (nearly) the same boundary as a better-known one: Bordeaux Supérieur and Crémant de
        Bordeaux on Bordeaux. Not outlined or labelled; still tappable through the profile's "also within".
  box   containers: appellations that hold several much smaller ones (Médoc, Haut-Médoc). Their outline and tint
        hand over to the ones inside as the reader zooms in.
  lab   id -> [first zoom, last zoom] of the name: when the shape is wide enough on screen to carry it, and, for a
        container, until it is far wider than a phone.
  site  id -> [first zoom, importance] for châteaux and estates; the default is [13, 3].
  gone  sites that only repeat a cru already drawn as a polygon.
"""
import json
import math
import re
import statistics
import unicodedata
from collections import defaultdict

# the famous name leads where a shorter one would win by rule
PREFER = {"it-verdicchio-dei-castelli-di-jesi", "it-brunello-di-montalcino", "it-vino-nobile-di-montepulciano", "it-frascati", "it-vernaccia-di-san-gimignano",
          "it-cerasuolo-di-vittoria", "it-valtellina-superiore", "it-vermentino-di-sardegna", "it-trentino", "fr-clairette-de-die",
          "bg-sandanski", "fr-champagne", "es-jerez-xeres-sherry", "fr-anjou", "fr-alsace", "fr-cotes-du-jura", "fr-limoux", "fr-bourgogne"}
UNDER_BOURGOGNE = {"fr-coteaux-bourguignons", "fr-bourgogne-aligote", "fr-bourgogne-mousseux", "fr-bourgogne-passe-tout-grains", "fr-cremant-de-bourgogne"}
BOX = {"it-langhe", "it-piemonte", "it-monferrato", "it-toscana", "it-colli-piacentini"}
NOT_GRAPES = {"nero", "bianco", "blanc", "blanco", "negro", "rouge", "rosso", "bianca", "white", "black", "monte", "rossa", "grande", "saint", "castel", "franc", "verde", "noire", "blanca", "tinta", "tinto", "branco", "wood", "grosse", "colli", "valle", "piccola", "romana", "romagna", "abruzzo", "toscana", "madeira", "beaune", "jerez", "champagne", "burgunder", "roter", "alba", "grigio", "niagara", "bourgogne", "alicante", "chernomorski", "teran"}
T1 = re.compile(r"^premier cru (classé|supérieur)|^premier grand cru classé a|^first growth|^premier cru supérieur|^grand cru \(aoc", re.I)
T2 = re.compile(r"cru classé|^grand cru|premier grand cru|erste|grosse lage|^vdp|cru bourgeois exceptionnel|pomerol", re.I)
CRU = {"mga", "grand_cru", "premier_cru", "lieu_dit", "cru", "vineyard"}


def fold(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def iou(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0
    area = lambda q: (q[2] - q[0]) * (q[3] - q[1])
    return w * h / (area(a) + area(b) - w * h)


def rank(index, sites, grapes=(), regions=()):
    core = [dict(a, area=max(a.get("area") or 0, .02)) for a in index if not a.get("fine") and a.get("bbox")]
    by = {a["id"]: a for a in core}
    kids = defaultdict(list)
    for a in core:
        if a.get("parent") in by:
            kids[a["parent"]].append(a)
    root = {a["id"]: a["id"] for a in core}

    def find(i):
        while root[i] != i:
            i = root[i]
        return i
    rows = sorted(core, key=lambda a: (a["country"], -a["area"]))
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if b["country"] != a["country"] or b["area"] < a["area"] * .85:
                break
            if iou(a["bbox"], b["bbox"]) > .93:
                root[find(b["id"])] = find(a["id"])
    groups = defaultdict(list)
    for a in core:
        groups[find(a["id"])].append(a)
    dup, lead = set(), {}
    for g in groups.values():
        g.sort(key=lambda a: (a["id"] not in PREFER, bool(re.search(r"cr[eé]mant|mousseux|ros[eé]|cabernet|muscat|macvin|qualit", a["name"], re.I)),
                              not a.get("prof"), len(a["name"]), a["id"]))
        for a in g:
            lead[a["id"]] = g[0]["id"]
            if a is not g[0]:
                dup.add(a["id"])
    if "fr-bourgogne" in by:
        dup |= UNDER_BOURGOGNE & set(by)
        dup.discard("fr-bourgogne")
    # soft: an appellation named for a grape that lies over a place-named one of similar size (Barbera d'Alba over
    # Barolo and Roero): the place leads, the grape one is not outlined and its name waits
    soft = set()
    inside = lambda p, b: b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]
    words = lambda a: set(fold(a["name"]).split())
    grapey = {a["id"] for a in core if words(a) & grapes}
    by_c = defaultdict(list)
    for a in core:
        by_c[a["country"]].append(a)
    for a in core:
        if a["id"] in grapey and a["id"] not in dup and a["id"] not in PREFER and a.get("lp"):
            for b in by_c[a["country"]]:
                if b["id"] in grapey or b["id"] in dup or not b.get("lp"):
                    continue
                k = b["area"] / a["area"]
                if .04 < k <= 1.5 and inside(b["lp"], a["bbox"]) and iou(a["bbox"], b["bbox"]) > .02:
                    soft.add(a["id"])
                    break
    held = defaultdict(list)
    for a in core:                       # what a boundary holds, counted once per distinct boundary, on its lead
        p = a.get("parent")
        if p in lead and a["id"] not in dup and a["id"] not in soft:
            held[lead[p]].append(a["area"])
    box = {i for i, v in held.items() if i not in dup and len(v) >= 3 and statistics.median(v) < .35 * by[i]["area"]}
    for a in sorted(core, key=lambda a: a["area"]):      # Médoc holds one thing, Haut-Médoc, but that is itself a container
        i = lead[a["id"]]
        if i not in box and i not in dup and any(b["id"] in box and b["area"] > .4 * by[i]["area"] for m in groups[find(i)] for b in kids[m["id"]]):
            box.add(i)
    box |= BOX & set(by)
    box -= dup | soft                    # each id in one list only: a repeated id makes MapLibre reject the layer
    soft -= dup
    lab = {}
    for a in core:
        if a["id"] in dup:
            continue
        w0, s0, e0, n0 = a["bbox"]
        lat = math.radians((s0 + n0) / 2)
        span = math.sqrt(max(.01, (e0 - w0) * 111.3 * math.cos(lat) * (n0 - s0) * 111.3))
        km = max(.3, math.sqrt(span * 1.6 * math.sqrt(a["area"])))
        z = lambda px: math.log2(px * math.cos(lat) / (.012776 * km))
        first = max(4, min(12, round(z(60))))
        lab[a["id"]] = [min(12, max(10, first + 3)) if a["id"] in soft else first, max(6, min(12, math.floor(z(950)))) if a["id"] in box else 24]
    fine = defaultdict(list)
    for a in index:
        if a.get("lp"):
            fine[fold(a["name"])].append(a["lp"])
            for x in a.get("alt") or []:
                fine[fold(x)].append(a["lp"])
    st, gone = {}, []
    for f in sites:
        p, (x, y) = f["properties"], f["geometry"]["coordinates"][:2]
        if p["kind"] in CRU and any(abs(q[0] - x) < .05 and abs(q[1] - y) < .035 for q in fine.get(fold(p["name"]), ())):
            gone.append(p["id"])
            continue
        c = p.get("class") or ""
        if T1.search(c):
            st[p["id"]] = [11, 1]
        elif T2.search(c):
            st[p["id"]] = [12, 2]
    rank.pairs = sorted((lead[i], i) for i in dup)
    rank.soft = sorted(soft)
    # regions: the parent leads (Bordeaux), its sub-regions (Libournais, Sauternais) follow from zoom 7. An appellation
    # that shares a region's name lets the region carry it until region names end, at 8.8
    box_of = {}
    for f in regions:
        xy = []
        def walk(c):
            if c and isinstance(c[0], (int, float)):
                xy.append(c)
            else:
                for x in c or []:
                    walk(x)
        walk((f.get("geometry") or {}).get("coordinates"))
        if xy:
            box_of[f["properties"]["id"]] = (min(p[0] for p in xy), min(p[1] for p in xy), max(p[0] for p in xy), max(p[1] for p in xy))
    reg = {}
    size = lambda b: max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    for f in regions:
        p = f["properties"]
        a = box_of.get(p["id"])
        sub = bool(a) and any(q["properties"]["country"] == p["country"] and (q["properties"].get("n") or 0) > (p.get("n") or 0) and q["properties"]["id"] in box_of
                              and max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1])) > .8 * size(a)
                              for q in regions for b in [box_of.get(q["properties"]["id"], (0, 0, 0, 0))])
        reg[p["id"]] = 7 if sub else 4
        for x in core:
            if x["id"] in lab and p.get("lp") and x.get("lp") and fold(x["name"]) == fold(p["name"]) and abs(x["lp"][0] - p["lp"][0]) < 1.2 and abs(x["lp"][1] - p["lp"][1]) < 1.2 and lab[x["id"]][1] >= 9:
                lab[x["id"]][0] = max(9, lab[x["id"]][0])
    return {"reg": reg, "dup": sorted(dup), "soft": sorted(soft), "box": sorted(box), "lab": lab, "site": st, "gone": sorted(gone)}


def write(site_dir):
    geo = site_dir / "data" / "geo"
    index = json.loads((geo / "_index.json").read_text(encoding="utf-8"))
    sites = json.loads((geo / "_sites.geojson").read_text(encoding="utf-8"))["features"]
    g = json.loads((site_dir / "data" / "content" / "global" / "grapes.json").read_text(encoding="utf-8"))
    g = g if isinstance(g, list) else g.get("grapes") or list(g.values())
    grapes = {w for x in g for w in fold(x["name"]).split() if len(w) > 4} - NOT_GRAPES
    regions = json.loads((geo / "_regions.geojson").read_text(encoding="utf-8"))["features"]
    r = rank(index, sites, grapes, regions)
    out, text = geo / "_rank.json", json.dumps(r, separators=(",", ":"), ensure_ascii=False)
    if not out.exists() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
    return r
