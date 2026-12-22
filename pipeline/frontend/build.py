#!/usr/bin/env python3
"""Assemble site/index.html from frontend/src/*.

Run: python3 -I /home/claude/winesite/frontend/build.py [--out DIR] [--test]
Sources: head.html, styles.css (+ v2.css), body.html, core.js, map.js, ui.js, vm.js and the v2 feature files,
then frontend/src/modules/*.js and *.css in filename order (each module in its own <script>), then boot.js.
modules/00_config.js gets its mode set: 'artifact' for site/index.html, 'gh' for dist-gh/index.html.
Re-run after the data changes: it bakes a manifest of the files under site/ (so the page never
requests a file that does not exist, which would log 404s) and the glyph ranges per font stack.
"""
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

# The pipeline lives in Tolar-dio/wine-world now; keep the original layout as the default and let VITIS_ROOT
# point at a working tree that mirrors it (frontend/ + site/ + work/ + dist-gh/).
ROOT = Path(os.environ.get("VITIS_ROOT", "/home/claude/winesite"))
SRC = ROOT / "frontend" / "src"
SITE = ROOT / "site"
OUT = SITE / "index.html"
MAPLIBRE = "6.19.0"   # ESM-only since 6.0: loaded as a module that sets window.maplibregl before boot


PBF_SRC = ROOT / "work" / "fonts_pbf"      # glyph PBFs built by scripts/fonts_build.js (kept out of site/)
GLYPHS_OUT = SITE / "fonts" / "glyphs.json"  # what ships: {fontstack: {"0-255": "<base64 pbf>", ...}}
# Only ranges that label text can use: Latin, Latin Extended A/B, Latin Extended Additional, general punctuation.
# safeLabel() in the page strips anything outside the ranges listed in the manifest.
GLYPH_RANGES = (0, 256, 512, 7680, 8192)


def pack_glyphs():
    """Pack the glyph PBFs into one JSON (the artifact host does not serve .pbf)."""
    out = {}
    if not PBF_SRC.exists():
        return json.loads(GLYPHS_OUT.read_text()) if GLYPHS_OUT.exists() else {}
    for d in sorted(PBF_SRC.iterdir()):
        if not d.is_dir():
            continue
        stack = {}
        for start in GLYPH_RANGES:
            f = d / f"{start}-{start + 255}.pbf"
            if f.exists():
                stack[f"{start}-{start + 255}"] = base64.b64encode(f.read_bytes()).decode("ascii")
        if stack:
            out[d.name] = stack
    GLYPHS_OUT.parent.mkdir(parents=True, exist_ok=True)
    GLYPHS_OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return out


def manifest(site: Path, glyphs_packed):
    files = []
    for p in sorted(site.rglob("*")):
        if p.is_file():
            r = p.relative_to(site).as_posix()
            if r == "index.html" or r.startswith("fonts/"):
                continue
            if p.stat().st_size == 0:
                continue
            files.append(r)
    # depth packs are built straight into the Pages tree (pipeline/DEPTH3D.md): list them too, so the page knows they exist
    depth = Path(os.environ.get("VITIS_DOCS", "/home/claude/wine-world/docs")) / "data" / "depth"
    if depth.is_dir():
        for p in sorted(depth.rglob("*")):
            if p.is_file() and p.stat().st_size:
                r = "data/depth/" + p.relative_to(depth).as_posix()
                if r not in files:
                    files.append(r)
    glyphs = {stack: sorted(int(k.split("-")[0]) for k in ranges) for stack, ranges in glyphs_packed.items()}
    return {"files": files, "glyphs": glyphs}


# The artifact host wraps the page in this skeleton; the GitHub Pages build adds it itself.
RESET = (":root{color-scheme:light}"   # the map runs edge to edge; the interface keeps clear of the notch by itself
         
         "body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}")
SKELETON = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<style>' + RESET + '</style>\n')
DIST_GH = ROOT / "dist-gh"


MAIN_JS = ("core.js", "map.js", "ui.js", "vm.js", "v2_map.js", "v2_profile.js", "v2_pwa.js")
MODE_MARK = "/*@mode*/'artifact'"


def esc_ascii(js):
    """keep a script pure ASCII so it survives any charset mix-up (backslash-u escapes are valid in strings and regexes)"""
    def esc_u(c):
        if ord(c) < 128:
            return c
        b = c.encode("utf-16-be")
        return "".join(f"\\u{int.from_bytes(b[i:i + 2], 'big'):04x}" for i in range(0, len(b), 2))
    return "".join(esc_u(c) for c in js)


def modules(ext):
    d = SRC / "modules"
    return sorted(d.glob("*" + ext), key=lambda q: q.name) if d.exists() else []


def monitor_js():
    """crash reporting (Pages build only): the vendored errors-only Sentry bundle, then src/monitor.js, which
    switches itself on only at vitismundi.app. Both run before the site's own scripts so early errors count."""
    v = ROOT / "frontend" / "vendor" / f"sentry-{SENTRY}.min.js"
    mon = SRC / "monitor.js"
    if not v.exists() or not mon.exists():
        return ""
    return ("<script>\n" + esc_ascii(v.read_text(encoding="utf-8")) + "\n</script>\n"
            + "<script>\n" + esc_ascii(mon.read_text(encoding="utf-8")) + "\n</script>\n")


def build(out=OUT, extra_files=(), wrap=False, mode="artifact"):
    css_ml = (ROOT / "frontend" / "maplibre-gl.css").read_text(encoding="utf-8")
    css = (SRC / "styles.css").read_text(encoding="utf-8")
    for extra_css in ("v2.css",):
        if (SRC / extra_css).exists():
            css += "\n/* " + extra_css + " */\n" + (SRC / extra_css).read_text(encoding="utf-8")
    for m in modules(".css"):
        css += "\n/* modules/" + m.name + " */\n" + m.read_text(encoding="utf-8")
    head = (SRC / "head.html").read_text(encoding="utf-8")
    if mode == "gh" and (SRC / "head_gh.html").exists():
        head += (SRC / "head_gh.html").read_text(encoding="utf-8")
    body = (SRC / "body.html").read_text(encoding="utf-8")
    js = "\n".join((SRC / n).read_text(encoding="utf-8") for n in MAIN_JS if (SRC / n).exists())
    scripts = ["<script>\n" + esc_ascii(js) + "\n</script>\n"]
    # every module runs in its own <script>, so an error in one cannot stop the others or the boot
    for m in modules(".js"):
        src = m.read_text(encoding="utf-8")
        if m.name == "00_config.js":
            src = src.replace(MODE_MARK, f"'{mode}'")
        scripts.append(f"<script data-module=\"{m.stem}\">\n/* modules/{m.name} */\n" + esc_ascii(src) + "\n</script>\n")
    scripts.append("<script>\n" + esc_ascii((SRC / "boot.js").read_text(encoding="utf-8")) + "\n</script>\n")
    m = manifest(SITE, GLYPHS)
    if extra_files:
        m["files"] = sorted(set(m["files"]) | set(extra_files))
    man = json.dumps(m, separators=(",", ":"))
    html = (
        head
        + "<style>\n/* maplibre-gl@" + MAPLIBRE + " */\n" + css_ml.strip() + "\n/* Vitis Mundi */\n" + css + "</style>\n"
        + body
        # module scripts run before DOMContentLoaded, and boot.js waits for it, so the map library is in place first;
        # MapLibre 6 starts its workers from the CDN itself (a same-origin blob that imports the worker module)
        + f'<script type="module">import * as maplibregl from "https://cdn.jsdelivr.net/npm/maplibre-gl@{MAPLIBRE}/dist/maplibre-gl.mjs"; window.maplibregl = maplibregl;</script>\n'
        + (f'<script src="https://cdn.jsdelivr.net/npm/pmtiles@{PMTILES}/dist/pmtiles.js"></script>\n' if mode == "gh" else "")
        + "<script>window.__VM_MANIFEST=" + man + ";window.__VM_BUILD={mode:'" + mode + "',tiles:'" + tiles_hash()
        + "',rel:'" + hashlib.sha1("".join(scripts).encode("utf-8")).hexdigest()[:10] + "'};</script>\n"
        + (monitor_js() if mode == "gh" else "")
        + "".join(scripts)
    )
    if wrap:
        # the title, metas and font links belong in <head>; everything from the first <style> on goes in it too,
        # the markup and scripts in <body>
        cut = html.index('<div id="app"')
        html = SKELETON + html[:cut] + "</head>\n<body>\n" + html[cut:] + "</body>\n</html>\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out, len(html.encode("utf-8")), len(m["files"])


GLYPHS = {}
SENTRY = "11.9.0"   # vendor/sentry-<ver>.min.js, built from @sentry/browser (errors only)
PMTILES = "3.2.1"


def tiles_hash():
    """short hash of the tile archives, appended to their URLs so caches never mix two builds. tiles.lock.json maps a
    content key (names, sizes, first and last 64 KB) to the published hash, so a fresh checkout does not change it"""
    lock = ROOT / "frontend" / "tiles.lock.json"
    k = hashlib.sha1()
    for p in sorted((SITE / "data" / "tiles").glob("*.pmtiles")):
        with open(p, "rb") as f:
            k.update(f"{p.name}:{p.stat().st_size}:".encode() + f.read(65536))
            f.seek(max(0, p.stat().st_size - 65536))
            k.update(f.read())
    known = json.loads(lock.read_text()) if lock.exists() else {}
    if k.hexdigest() in known:
        return known[k.hexdigest()]
    h = hashlib.sha1()
    d = SITE / "data" / "tiles"
    for p in sorted(d.glob("*.pmtiles")) if d.exists() else []:
        st = p.stat()
        h.update(f"{p.name}:{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:8]

def arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


if __name__ == "__main__":
    GLYPHS.update(pack_glyphs())
    print(f"wrote {GLYPHS_OUT} ({GLYPHS_OUT.stat().st_size / 1024:.0f} KB, " + ", ".join(f"{k}: {len(v)} ranges" for k, v in GLYPHS.items()) + ")")
    sys.path.insert(0, str(ROOT / "frontend"))
    import build_light
    print(f"wrote the light index, glyph ranges and climate table ({build_light.write(SITE, GLYPHS)} places)")
    import build_rank
    rk = build_rank.write(SITE)
    print(f"wrote the map ranking: {len(rk['dup'])} twin boundaries, {len(rk['box'])} containers, {len(rk['gone'])} repeated sites")
    out_dir = arg("--out")
    if out_dir:
        # a private build for another engineer: DIR/index.html (artifact mode) and DIR/gh.html (Pages mode);
        # serve it with: python3 -I frontend/serve.py 8770 --root DIR  (data still comes from site/)
        d = Path(out_dir).resolve()
        o, n, k = build(d / "index.html", wrap=True, mode="artifact")
        print(f"wrote {o} ({n/1024:.0f} KB, artifact mode, manifest {k} files)")
        o, n, k = build(d / "gh.html", wrap=True, mode="gh")
        print(f"wrote {o} ({n/1024:.0f} KB, gh mode)")
        sys.exit(0)
    o, n, k = build()
    print(f"wrote {o} ({n/1024:.0f} KB, manifest {k} files)")
    DIST_GH.mkdir(exist_ok=True)
    o, n, k = build(DIST_GH / "index.html", wrap=True, mode="gh")
    print(f"wrote {o} ({n/1024:.0f} KB; standalone page for GitHub Pages, same relative data paths as site/)")
    try:
        sys.path.insert(0, str(ROOT / "frontend"))
        import pwa_assets
        for line in pwa_assets.write(DIST_GH):
            print(line)
    except ImportError:
        pass
    if "--test" in sys.argv:
        fix = ROOT / "work" / "fe_fixtures"
        extra = [q.relative_to(fix).as_posix() for q in fix.rglob("*") if q.is_file() and q.name != "index.html"]
        o, n, k = build(fix / "index.html", extra, wrap=True)
        print(f"wrote test page {o} (manifest {k} files incl. {len(extra)} fixtures)")
