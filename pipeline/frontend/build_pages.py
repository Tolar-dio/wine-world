#!/usr/bin/env python3
"""Readable pages for every appellation, region, country and grape: docs/wine/<id>/, docs/grape/<id>/, two indexes, a
404, sitemap.xml and robots.txt. Built from the same content files the atlas uses; each opens its place on the globe.
They are what search engines and link previews see, since the atlas itself is one address with a #hash.

Run after deploy_gh.py:  python3 -I pipeline/frontend/build_pages.py [docs dir]
"""
import html
import json
import math
import re
import shutil
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

DOCS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "docs"
D = DOCS / "data"
SITE = "https://vitismundi.app"
STYLE = {"red": "Red", "white": "White", "rose": "Rosé", "sparkling": "Sparkling", "sweet": "Sweet", "fortified": "Fortified", "orange": "Orange", "mixed": "Red and white"}
COL = {"red": "#8e1f3b", "white": "#b0952a", "rose": "#d26c5c", "sparkling": "#9c9a2c", "sweet": "#c4860f", "fortified": "#8a4a22", "orange": "#cf6219", "mixed": "#7a7090"}


def load(p, default=None):
    p = D / p
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


e = lambda s: html.escape(str(s), quote=True)
inl = lambda s: re.sub(r"(?<!\*)\*([^*\n]{1,80})\*(?!\*)", r"<em>\1</em>", e(s))
para = lambda s: "".join(f"<p>{inl(x)}</p>" for x in re.split(r"\n\s*\n", (s or "").strip()) if x.strip())


def fold(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def short(s, n=155):
    s = re.sub(r"\s+", " ", (s or "").replace("*", "")).strip()
    if len(s) <= n:
        return s
    cut = s[:n]
    k = max(cut.rfind(". "), cut.rfind("; "))
    return cut[:k + 1] if k > 80 else cut[:cut.rfind(" ")].rstrip(",;:") + "…"


def outline(geom, style):
    """the boundary as a small inline map: at most 40 rings, about 1,100 points"""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]] if geom["type"] == "Polygon" else []
    rings = [p[0] for p in polys if p and len(p[0]) > 3]
    if not rings:
        return ""
    ar = lambda r: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:]))) / 2
    rings = sorted(rings, key=ar, reverse=True)[:40]
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    k = math.cos(math.radians((min(ys) + max(ys)) / 2))
    w, h = (max(xs) - min(xs)) * k or 1e-6, (max(ys) - min(ys)) or 1e-6
    s = min(600 / w, 300 / h)
    W, H = w * s + 20, h * s + 20
    tot = sum(len(r) for r in rings)
    step = max(1, math.ceil(tot / 1100))
    out = []
    for r in rings:
        q, last = [], None
        for i, p in enumerate(r[:-1]):
            if i % step and len(r) > 12:
                continue
            c = (round((p[0] - min(xs)) * k * s + 10, 1), round((max(ys) - p[1]) * s + 10, 1))
            if c != last:
                q.append(c)
                last = c
        if len(q) > 2:
            out.append("M" + "L".join(f"{x:g} {y:g}" for x, y in q) + "Z")
    if not out:
        return ""
    c = COL.get(style, COL["mixed"])
    return f'<svg viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="Outline of the zone"><path d="{"".join(out)}" fill="{c}" fill-opacity=".16" stroke="{c}" stroke-width="1.4" stroke-linejoin="round"/></svg>'


CSS = """@import url("https://fonts.googleapis.com/css2?family=IM+Fell+English:ital@0;1&family=IM+Fell+English+SC&family=Literata:ital,opsz,wght@0,7..72,400;0,7..72,600;1,7..72,400&display=swap");
:root{--bg:#fbfaf7;--bg2:#f1efe8;--ink:#1c2030;--mut:#5d6577;--rule:rgba(28,32,48,.18);--ac:#8e1f3b;--on:#fbfaf7;color-scheme:light dark}
@media(prefers-color-scheme:dark){:root{--bg:#151a28;--bg2:#1d2332;--ink:#ebe6dc;--mut:#9aa1b2;--rule:rgba(235,230,220,.18);--ac:#e58a9c;--on:#151a28}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.62 Literata,Georgia,serif;-webkit-text-size-adjust:100%}
a{color:var(--ac);text-underline-offset:3px;text-decoration-thickness:1px}
.top{display:flex;align-items:center;gap:18px;padding:max(12px,env(safe-area-inset-top)) max(18px,env(safe-area-inset-right)) 12px max(18px,env(safe-area-inset-left));border-bottom:1px solid var(--rule)}
.top .b{font:italic 26px/1 "IM Fell English",Georgia,serif;color:var(--ink);text-decoration:none;margin-right:auto}
.top a:not(.b){font:17px "IM Fell English SC",Georgia,serif;text-decoration:none;color:var(--mut);padding:8px 0}
main{max-width:700px;margin:0 auto;padding:26px 18px 60px}
.crumb{font-size:14.5px;color:var(--mut);margin:0 0 18px}.crumb a{text-decoration:none}
.eye{font:17px "IM Fell English SC",Georgia,serif;color:var(--mut);margin:0}
h1{font:italic 400 clamp(38px,9vw,56px)/1.05 "IM Fell English",Georgia,serif;margin:2px 0 12px;text-wrap:balance}
h2{font:400 21px "IM Fell English SC",Georgia,serif;margin:36px 0 8px;padding-top:14px;border-top:1px solid var(--rule)}
.lede{font:italic 22px/1.35 "IM Fell English",Georgia,serif;margin:0 0 18px;text-wrap:pretty}
.go{display:inline-block;background:var(--ac);color:var(--on);text-decoration:none;padding:12px 20px;border-radius:3px;font-weight:600;margin:6px 0 20px}
dl{display:flex;flex-wrap:wrap;border-top:1px solid var(--rule);margin:20px 0}
dl div{flex:1 1 150px;padding:9px 14px 9px 0;border-bottom:1px solid var(--rule)}dt{font:15px "IM Fell English SC",Georgia,serif;color:var(--mut)}dd{margin:0}
figure{margin:18px 0}figure img{display:block;width:100%;height:auto;border-radius:3px;background:var(--bg2)}figcaption{font-size:13.5px;color:var(--mut);margin-top:6px}
.shape{background:var(--bg2);border-radius:3px;padding:16px;margin:18px 0}.shape svg{display:block;width:100%;max-height:300px}
.note{border-left:2px solid var(--ac);padding:2px 0 2px 16px;margin:24px 0;font-style:italic}
.links{list-style:none;padding:0;margin:8px 0;columns:2;column-gap:26px}.links li{break-inside:avoid;padding:3px 0}
@media(max-width:480px){.links{columns:1}.top{gap:14px}}
footer{max-width:700px;margin:0 auto;padding:18px;border-top:1px solid var(--rule);font-size:14.5px;color:var(--mut)}
"""


def page(path, title, desc, body, crumbs=(), image=None, ld=None, noindex=False):
    url = f"{SITE}/{path}"
    img = image or f"{SITE}/icons/share.jpg"
    lds = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": f"{SITE}/{u}"} for i, (n, u) in enumerate([*crumbs, (title, path)])]}] if crumbs else []
    if ld:
        lds.append({"@context": "https://schema.org", **ld, "url": url})
    cr = f'<p class="crumb">{" › ".join(f"<a href=/{e(u)}>{e(n)}</a>" for n, u in crumbs)}</p>' if crumbs else ""
    jl = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")}</script>' for x in lds)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)} · Vitis Mundi</title><meta name="description" content="{e(desc)}">
{'<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{e(url)}">'}
<meta property="og:site_name" content="Vitis Mundi"><meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:image" content="{e(img)}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icons/icon-192.png"><link rel="stylesheet" href="/wine/s.css">{jl}</head>
<body><header class="top"><a class="b" href="/">Vitis Mundi</a><a href="/wine/">Places</a><a href="/grape/">Grapes</a></header>
<main>{cr}{body}</main>
<footer>Vitis Mundi is an atlas of the world's wine places on one globe. <a href="/">Open the globe</a> · <a href="/#about">Sources</a></footer></body></html>
"""


def facts(items):
    rows = "".join(f"<div><dt>{e(k)}</dt><dd>{v}</dd></div>" for k, v in items if v)
    return f"<dl>{rows}</dl>" if rows else ""


def figure(ph):
    if not ph:
        return "", None
    p = ph[0]
    cap = e(p.get("caption") or "")
    fig = (f'<figure><img src="{e(p["thumb"])}" width="{p.get("w") or 960}" height="{p.get("h") or 640}" alt="{cap}" onerror="this.parentNode.remove()"><figcaption>{cap}{". " if cap else ""}'
           f'<a href="{e(p.get("page") or "")}" rel="noopener">{e(p.get("author") or "Wikimedia Commons")}</a>, {e(p.get("license") or "")}</figcaption></figure>')
    return fig, p["thumb"]


def ul(links):
    return f'<ul class="links">{"".join(f"<li><a href=/{e(u)}>{e(n)}</a></li>" for n, u in links)}</ul>' if links else ""


def main():
    idx = {a["id"]: a for a in load("geo/_index.json") if not a.get("fine")}
    countries = load("geo/_countries.json")
    gl = load("content/global/grapes.json")["grapes"]
    vari = load("geo/_varieties.json") or {}
    gph = load("photos/_global.json") or {}
    out, urls = {}, []
    gname = {}
    for g in gl:
        for n in [g["name"], *(g.get("synonyms") or [])]:
            gname.setdefault(fold(n), g["id"])
    all_app = {}
    listing = []
    for cf in sorted((D / "content").glob("[a-z][a-z].json")):
        iso = cf.stem
        c = json.loads(cf.read_text(encoding="utf-8"))
        co = c["country"]
        cn = co["name"]
        photos = load(f"photos/{iso}.json") or {}
        geo = load(f"geo/{iso}.geojson") or {"features": []}
        shapes = {f["properties"]["id"]: f for f in geo["features"]}
        regs = {r["id"]: r for r in c.get("regions") or []}
        in_reg = defaultdict(list)
        apps = []
        for pid, p in c["profiles"].items():
            if len(p.get("summary") or "") < 80:
                continue
            a = idx.get(pid, {})
            pr = (shapes.get(pid) or {}).get("properties", {})
            name = p.get("name") or a.get("name")
            path = f"wine/{pid}/"
            style = p.get("dominant_style") or a.get("style")
            reg, sub = regs.get(p.get("region_id")), regs.get(p.get("subregion_id"))
            chain = [("Places", "wine/"), (cn, f"wine/{iso}/")] + [(r["name"], f"wine/{r['id']}/") for r in (reg, sub if sub is not reg else None) if r and fold(r["name"]) != fold(name)]
            for r in (reg, sub):
                if r and (name, path) not in in_reg[r["id"]]:
                    in_reg[r["id"]].append((name, path))
            apps.append((name, path))
            all_app[pid] = (name, path, cn)
            cl = pr.get("clim") or {}
            fig, img = figure(photos.get(pid))
            shp = outline(shapes[pid]["geometry"], style) if pid in shapes and pr.get("bq") != "point" else ""
            gr = p.get("grapes") or ""
            gtxt = ", ".join(f'<a href="/grape/{gname[fold(re.sub(r"[(].*", "", x))]}/">{e(x.strip())}</a>' if fold(re.sub(r"[(].*", "", x)) in gname else e(x.strip()) for x in re.split(r",\s*(?![^()]*\))", gr)) if isinstance(gr, str) and len(gr) < 400 else inl(gr if isinstance(gr, str) else "")
            styles = ", ".join(STYLE.get(s, s) for s in p.get("styles") or [])
            ha = p.get("area_ha")
            place = " in ".join(x for x in [reg["name"] if reg and fold(reg["name"]) != fold(name) else "", cn] if x)
            body = (f'<p class="eye">{e(p.get("cat") or a.get("cat") or "Appellation")} · {e(place.replace(" in ", ", "))}</p><h1>{e(name)}</h1>{fig}'
                    f'<a class="go" href="/#{e(pid)}">See {e(name)} on the globe</a>'
                    + para(p.get("summary"))
                    + facts([("Wine", e(styles)), ("Under vine", f"{ha:,.0f} ha" if isinstance(ha, (int, float)) and ha else ""), ("Created", e(p.get("created") or "")),
                             ("Growing season", f'{cl["gst"]} °C' if cl.get("gst") is not None else ""), ("Rain a year", f'{cl["prec"]:,} mm' if cl.get("prec") is not None else "")])
                    + (f"<h2>The ground</h2>{para(p['terroir'])}" if p.get("terroir") else "")
                    + (f'<div class="shape">{shp}</div>' if shp else "")
                    + (f"<h2>Grapes</h2><p>{gtxt}</p>" if gtxt else "")
                    + (f"<h2>Producers to know</h2><p>{e(', '.join(x if isinstance(x, str) else x.get('name', '') for x in p['producers']))}</p>" if p.get("producers") else "")
                    + (f'<p class="note">{inl(p["nerd_note"])}</p>' if p.get("nerd_note") else ""))
            near = sorted(((x[0] - a["lp"][0]) ** 2 + (x[1] - a["lp"][1]) ** 2, i) for i, b in idx.items() if i != pid and i in c["profiles"] and len(c["profiles"][i].get("summary") or "") >= 80 and (x := b.get("lp"))) [:8] if a.get("lp") else []
            body += f"<h2>Nearby</h2>{ul([(c['profiles'][i].get('name') or idx[i]['name'], f'wine/{i}/') for _, i in near])}" if near else ""
            desc = short(p.get("summary"))
            out[path] = page(path, f"{name}, {cn}" if fold(cn) not in fold(name) else name, desc, body, chain, img, {"@type": "Place", "name": name, "description": desc, **({"geo": {"@type": "GeoCoordinates", "latitude": a["lp"][1], "longitude": a["lp"][0]}} if a.get("lp") else {})})
            urls.append(path)
        for rid, r in regs.items():
            if len(r.get("summary") or "") < 80:
                continue
            path = f"wine/{rid}/"
            fig, img = figure(photos.get(rid))
            par = regs.get(r.get("parent_region")) or next((x for x in regs.values() if r.get("parent_region") and x["name"] == r["parent_region"]), None)
            body = (f'<p class="eye">Wine region · {e(cn)}</p><h1>{e(r["name"])}</h1>' + (f'<p class="lede">{inl(r["tagline"])}</p>' if r.get("tagline") else "") + fig
                    + f'<a class="go" href="/#{e(rid)}">See {e(r["name"])} on the globe</a>' + para(r.get("summary"))
                    + "".join(f"<h2>{t}</h2>{para(r[k])}" for k, t in (("terroir", "The ground"), ("grapes", "Grapes"), ("styles", "In the glass"), ("history", "History"), ("classification", "How the wines are ranked")) if isinstance(r.get(k), str) and r[k])
                    + (f"<h2>Appellations</h2>{ul(sorted(in_reg[rid], key=lambda x: fold(x[0])))}" if in_reg.get(rid) else ""))
            out[path] = page(path, f"{r['name']} wine region, {cn}", short(r.get("tagline") or r["summary"]), body, [("Places", "wine/"), (cn, f"wine/{iso}/")] + ([(par["name"], f"wine/{par['id']}/")] if par else []), img)
            urls.append(path)
        path = f"wine/{iso}/"
        fig, img = figure(photos.get(iso))
        body = (f'<p class="eye">Wine country</p><h1>{e(cn)}</h1>' + (f'<p class="lede">{inl(co["tagline"])}</p>' if co.get("tagline") else "") + fig
                + f'<a class="go" href="/#{iso}">See {e(cn)} on the globe</a>' + para(co.get("overview"))
                + "".join(f"<h2>{t}</h2>{para(co[k])}" for k, t in (("classification", "Wine law"), ("climate_soils", "Climate and soils")) if isinstance(co.get(k), str) and co[k])
                + (f"<h2>Regions</h2>{ul(sorted([(r['name'], 'wine/' + r['id'] + '/') for r in regs.values() if 'wine/' + r['id'] + '/' in out], key=lambda x: fold(x[0])))}" if regs else "")
                + (f"<h2>Appellations</h2>{ul(sorted(apps, key=lambda x: fold(x[0])))}" if apps else ""))
        out[path] = page(path, f"Wine in {cn}", short(co.get("tagline") or co.get("overview")), body, [("Places", "wine/")], img)
        urls.append(path)
        listing.append((cn, path, len(apps)))
    grapes = []
    for g in gl:
        path = f"grape/{g['id']}/"
        fig, img = figure(gph.get(g["id"]))
        ids = [i for i in vari.get(g["id"], []) if i in all_app]
        kin = lambda ns, ii: ", ".join(f'<a href="/grape/{i}/">{e(n)}</a>' if i else e(n) for n, i in zip(ns or [], (ii or []) + [None] * 99))
        body = (f'<p class="eye">{"Black" if g.get("color") == "red" else "Pale"}-skinned grape</p><h1>{e(g["name"])}</h1>' + (f'<p class="lede">Also {e(", ".join(g["synonyms"][:6]))}</p>' if g.get("synonyms") else "") + fig
                + f'<a class="go" href="/#grape-{e(g["id"])}">See where {e(g["name"])} grows</a>' + para(g.get("profile"))
                + facts([("From", e((g.get("origin") or {}).get("place") or "")), ("Parents", kin(g.get("parents"), g.get("parent_ids"))), ("Offspring", kin(g.get("offspring"), g.get("offspring_ids")))])
                + (f"<h2>Parentage</h2>{para(g['parentage_note'])}" if g.get("parentage_note") else "") + (f"<h2>Plantings</h2>{para(g['hectares'])}" if isinstance(g.get("hectares"), str) else "")
                + (f'<p class="note">{inl(g["trivia"])}</p>' if g.get("trivia") else "")
                + (f"<h2>Where it is allowed</h2>{ul(sorted([(all_app[i][0] + ', ' + all_app[i][2], all_app[i][1]) for i in ids], key=lambda x: fold(x[0]))[:60])}" if ids else ""))
        out[path] = page(path, f"{g['name']} grape", short(g.get("profile")), body, [("Grapes", "grape/")], img)
        urls.append(path)
        grapes.append((g["name"], path))
    out["wine/"] = page("wine/", "Wine places of the world", f"{len(all_app):,} appellations in {len(listing)} countries, each with its story, ground, grapes and boundary.", f'<h1>Wine places of the world</h1><p class="lede">{len(all_app):,} appellations in {len(listing)} countries. Pick a country, or open the globe.</p><a class="go" href="/">Open the globe</a>' + ul([(n, u) for n, u, _ in sorted(listing, key=lambda x: fold(x[0]))]))
    out["grape/"] = page("grape/", "Wine grapes", f"{len(grapes)} wine grapes: parentage, home ground and where each is allowed.", f'<h1>Wine grapes</h1><p class="lede">{len(grapes)} varieties, with their parents, their home ground and the places that allow them.</p>' + ul(sorted(grapes, key=lambda x: fold(x[0]))))
    urls += ["wine/", "grape/"]
    # a region too thin for a page of its own: keep the words, drop the link
    for k, h in out.items():
        out[k] = re.sub(r'<a href="?/((?:wine|grape)/[^">]*)"?>(.*?)</a>', lambda m: m[0] if m[1] in out else m[2], h)
    for d in ("wine", "grape"):
        shutil.rmtree(DOCS / d, ignore_errors=True)
    for path, h in out.items():
        p = DOCS / path / "index.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(h, encoding="utf-8")
    (DOCS / "wine" / "s.css").write_text(CSS, encoding="utf-8")
    (DOCS / "404.html").write_text(page("404.html", "No vines here", "This page does not exist.", '<p class="eye">Page not found</p><h1>No vines here</h1><p>The address may be cut short, or the place renamed.</p><a class="go" href="/">Open the globe</a><p><a href="/wine/">Browse every place</a> or <a href="/grape/">every grape</a>.</p><script>var m=location.pathname.match(/^\\/(wine|grape)\\/([a-z0-9-]+)\\/?$/);if(m)location.replace("/#"+(m[1]=="grape"?"grape-":"")+m[2])</script>', noindex=True), encoding="utf-8")
    sm = "".join(f"<url><loc>{SITE}/{u}</loc></url>" for u in ["", "academy/", *sorted(urls)])
    (DOCS / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>', encoding="utf-8")
    (DOCS / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    # every internal link must resolve
    bad = {m for h in out.values() for m in re.findall(r'href="?/((?:wine|grape)/[^">]*)', h) if m != "wine/s.css" and m not in out}
    print(f"{len(out)} pages, {sum(len(h.encode()) for h in out.values()) / 1e6:.1f} MB; dead links: {len(bad)} {sorted(bad)[:8]}")


main()
