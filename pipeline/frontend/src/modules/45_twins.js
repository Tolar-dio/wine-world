/* modules/45_twins.js: Climate twins. Pick an appellation and every other one on the globe is coloured by how close
   its climate is, with a slider that warms the starting place. Data: data/geo/_climate.json (build_light.py), the
   atlas's own climate normals averaged over each appellation.

   Closeness is a standardised distance over five measures. The two that swing with the vintage, growing-season
   temperature and rain, are divided by the chosen place's own year-to-year spread (detrended), after the sigma
   dissimilarity idea of Mahony et al. 2017: a gap of 1 is the gap between two ordinary years there. The other three
   (day-night range, how far the hottest month rises above the season, rain outside the season) have no yearly record
   here and use fixed units. It compares weather only: soils, slope and people are not in it. */
(() => {
  'use strict';
  if (!window.VM || !VM.panel) return;
  const { esc } = VM.util;
  const FILE = 'data/geo/_climate.json';
  if (!has(FILE)) return;
  let T = null, _load = null, cur = null, warm = 0, token = 0;
  const ST = { on: false };

  const load = () => _load || (_load = getJSON(FILE).then(j => {
    const rows = rowsOf(j) || [];
    for (const r of rows) {
      r.sw = r.mjt - r.gst; r.lg = Math.log(r.gsp + 40); r.lw = Math.log(Math.max(0, r.prec - r.gsp) + 80);
    }
    T = { rows, by: new Map(rows.map(r => [r.id, r])) };
    return T;
  }));
  /* a cru or commune without its own row borrows the smallest appellation around it that has one */
  function rowFor(id) {
    for (let i = 0; id && i < 8; i++) {
      if (T.by.has(id)) return T.by.get(id);
      const a = D.byId.get(id) || D.feat.get(id);
      id = a && a.parent;
    }
    return null;
  }
  function dist(q, r, dT) {
    const a = (r.gst - q.gst - dT) / Math.max(0.45, q.st || 0.66), b = (r.lg - q.lg) / Math.max(0.15, q.sr || 0.22),
      c = (r.dtr - q.dtr) / 1.8, d = (r.sw - q.sw) / 0.9, e = (r.lw - q.lw) / 0.4;
    return Math.sqrt((a * a * 1.6 + b * b + c * c + d * d + e * e * 0.7) / 5.3);
  }
  function rank(q, dT) {
    const out = [];
    for (const r of T.rows) if (r.id !== q.id) out.push({ r, d: dist(q, r, dT) });
    return out.sort((a, b) => a.d - b.d);
  }
  /* one per country, preferring a place with a written profile when two are as good as each other */
  function abroad(q, list, n) {
    const best = new Map();
    for (const x of list) {
      if (x.r.country === q.country) continue;
      const s = x.d + (x.r.prof ? 0 : 0.15) + (x.r.er > 900 ? 0.15 : 0), b = best.get(x.r.country);
      if (!b || s < b.s) best.set(x.r.country, { ...x, s });
    }
    return [...best.values()].sort((a, b) => a.d - b.d).slice(0, n);
  }
  const LAND = { us: 'n', ca: 'n', mx: 'n', ar: 's', cl: 's', uy: 's', br: 's', bo: 's', pe: 's', au: 'o', nz: 'o', za: 'a', ma: 'a', tn: 'a', dz: 'a', eg: 'a', et: 'a', jp: 'e', cn: 'e', kr: 'e', in: 'e' };
  const land = r => LAND[r.country] || 'w';
  const overseas = (q, list, n) => abroad(q, list.filter(x => land(x.r) !== land(q)), n);
  const nearby = (q, list, n) => abroad(q, list.filter(x => land(x.r) === land(q)), n);
  const MOUNT = r => r.er != null && r.er > 900;   /* the average mixes valley floor and high ground */
  const WORD = d => d < 0.6 ? 'Near identical' : d < 1 ? 'Very close' : d < 1.6 ? 'Similar' : d < 2.4 ? 'Loosely alike' : 'Distant';
  function gap(q, r, dT) {
    const t = r.gst - q.gst - dT, p = r.gsp - q.gsp, n = r.dtr - q.dtr, out = [];
    out.push(Math.abs(t) < 0.25 ? 'same warmth' : `${Math.abs(t).toFixed(1)}° ${t > 0 ? 'warmer' : 'cooler'}`);
    out.push(Math.abs(p) < Math.max(25, q.gsp * 0.08) ? 'same summer rain' : `${Math.round(Math.abs(p) / 10) * 10} mm ${p > 0 ? 'wetter' : 'drier'}`);
    if (Math.abs(n) >= 1.5) out.push(n > 0 ? 'colder nights' : 'milder nights');
    return out.join(', ');
  }

  /* ---------- on the globe ---------- */
  function arc(a, b) {
    const R = Math.PI / 180, v = p => [Math.cos(p[1] * R) * Math.cos(p[0] * R), Math.cos(p[1] * R) * Math.sin(p[0] * R), Math.sin(p[1] * R)];
    const A = v(a), B = v(b), w = Math.acos(Math.min(1, Math.max(-1, A[0] * B[0] + A[1] * B[1] + A[2] * B[2])));
    if (w < 0.01) return null;
    const n = Math.max(8, Math.ceil(w / 0.04)), out = [];
    let prev = null;
    for (let i = 0; i <= n; i++) {
      const s = Math.sin((1 - i / n) * w) / Math.sin(w), t = Math.sin(i / n * w) / Math.sin(w);
      const x = s * A[0] + t * B[0], y = s * A[1] + t * B[1], z = s * A[2] + t * B[2];
      let lon = Math.atan2(y, x) / R;
      if (prev !== null) { while (lon - prev > 180) lon -= 360; while (lon - prev < -180) lon += 360; }
      prev = lon;
      out.push([lon, Math.atan2(z, Math.hypot(x, y)) / R]);
    }
    return out;
  }
  const FC = f => ({ type: 'FeatureCollection', features: f });
  const RAMP = () => TOK.dark ? ['#ffe08a', '#e8a13c', '#b05a4a', '#5a4a6a'] : ['#8e1f3b', '#c8553a', '#dba45a', '#b9b6ac'];
  function paint(q, list, top) {
    if (!map || !APP.mapReady) return;
    const pts = FC(list.filter(x => x.d < 6).map(x => ({ type: 'Feature', properties: { id: x.r.id, d: +x.d.toFixed(2), n: x.r.name }, geometry: { type: 'Point', coordinates: x.r.lp } })).reverse());
    const lines = FC(top.map(x => ({ x, c: arc(q.lp, x.r.lp) })).filter(o => o.c).map(o => ({ type: 'Feature', properties: { d: o.x.d }, geometry: { type: 'LineString', coordinates: o.c } })));
    const lab = FC([{ type: 'Feature', properties: { lab: safeLabel(q.name, 'atlas-italic'), me: 1 }, geometry: { type: 'Point', coordinates: q.lp } }]
      .concat(top.map(x => ({ type: 'Feature', properties: { lab: safeLabel(x.r.name, 'atlas-italic'), me: 0 }, geometry: { type: 'Point', coordinates: x.r.lp } }))));
    if (!map.getSource('tw')) {
      map.addSource('tw', { type: 'geojson', data: pts });
      map.addSource('tw-l', { type: 'geojson', data: lines });
      map.addSource('tw-n', { type: 'geojson', data: lab });
      map.addLayer({ id: 'tw-pt', type: 'circle', source: 'tw', paint: {} });
      map.addLayer({ id: 'tw-arc', type: 'line', source: 'tw-l', layout: { 'line-cap': 'round' }, paint: {} });
      map.addLayer({ id: 'tw-me', type: 'circle', source: 'tw-n', paint: {} });
      map.addLayer({ id: 'tw-lab', type: 'symbol', source: 'tw-n', layout: { 'text-field': ['get', 'lab'], 'text-font': F_IT, 'text-size': ['case', ['==', ['get', 'me'], 1], 17, 14], 'text-offset': [0, 0.9], 'text-anchor': 'top', 'text-max-width': 9, 'symbol-sort-key': ['-', 1, ['get', 'me']] }, paint: {} });
    } else {
      map.getSource('tw').setData(pts); map.getSource('tw-l').setData(lines); map.getSource('tw-n').setData(lab);
    }
    const c = RAMP(), col = ['interpolate', ['linear'], ['get', 'd'], 0.4, c[0], 1.1, c[1], 2, c[2], 3.2, c[3]];
    const P = (l, o) => { for (const [k, v] of Object.entries(o)) map.setPaintProperty(l, k, v); };
    const near = ['interpolate', ['linear'], ['get', 'd'], 0.5, 1, 2.6, 0.38];
    P('tw-pt', { 'circle-color': col, 'circle-radius': ['interpolate', ['linear'], ['zoom'], 1, ['*', 4.6, near], 5, ['*', 9, near], 8, ['*', 12, near]], 'circle-opacity': ['interpolate', ['linear'], ['get', 'd'], 0.8, 0.95, 3, 0.4], 'circle-stroke-width': ['case', ['<', ['get', 'd'], 1], 0.8, 0], 'circle-stroke-color': TOK.panel });
    P('tw-arc', { 'line-color': c[0], 'line-width': 1.6, 'line-opacity': 0.75 });
    P('tw-me', { 'circle-radius': ['case', ['==', ['get', 'me'], 1], 7, 4.5], 'circle-color': ['case', ['==', ['get', 'me'], 1], TOK.highlight, c[0]], 'circle-stroke-width': 2, 'circle-stroke-color': TOK.panel });
    P('tw-lab', { 'text-color': TOK.text, 'text-halo-color': TOK.halo, 'text-halo-width': 1.8 });
    for (const l of ['tw-pt', 'tw-arc', 'tw-me', 'tw-lab']) map.setLayoutProperty(l, 'visibility', 'visible');
    ST.on = true;
    $('#app').dataset.twins = '1';
    hush();
  }
  /* the wine-colour dots step aside, including any that arrive while the twins are showing */
  const QUIET = ['ov-glow', 'ov-core', 'extra-glow', 'extra-pt', 'extra-fpt'];
  function hush() { if (ST.on) for (const l of QUIET) if (map.getLayer(l) && map.getLayoutProperty(l, 'visibility') !== 'none') map.setLayoutProperty(l, 'visibility', 'none'); }
  VM.on('map:ready', () => map.on('idle', hush));
  /* while the twins show, a tap on a dot opens that place instead of the country under it */
  APP.tapFirst = e => {
    if (!ST.on || !map.getLayer('tw-pt')) return false;
    const r = isPhone() ? 14 : 7, f = map.queryRenderedFeatures([[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]], { layers: ['tw-me', 'tw-pt'] });
    if (!f.length) return false;
    const near = f.filter(x => x.properties.id).map(x => { const p = map.project(x.geometry.coordinates); return [Math.hypot(p.x - e.point.x, p.y - e.point.y), x.properties.id]; }).sort((a, b) => a[0] - b[0])[0];
    if (!near) return false;
    APP._opts = {}; APP.nav(near[1]);
    return true;
  };
  function clear() {
    if (!ST.on || !map) return;
    ST.on = false; cur = null; warm = 0;
    for (const l of ['tw-pt', 'tw-arc', 'tw-me', 'tw-lab']) if (map.getLayer(l)) map.setLayoutProperty(l, 'visibility', 'none');
    delete $('#app').dataset.twins;
    for (const l of QUIET) if (map.getLayer(l)) map.setLayoutProperty(l, 'visibility', S.layers.apps ? 'visible' : 'none');
  }

  /* ---------- the page ---------- */
  function grapesOf(q, list) {
    const V = D.varieties || {}, near = new Map();
    for (const x of list) { if (x.d > 1.7 || near.size > 160) break; near.set(x.r.id, Math.exp(-x.d * x.d)); }
    const own = new Set(), out = [];
    let tot = 0;
    for (const w of near.values()) tot += w;
    if (!tot) return { own, out };
    for (const [g, ids] of Object.entries(V)) {
      if (ids.includes(q.id)) own.add(g);
      let w = 0, n = 0; const lands = new Set();
      for (const id of ids) { const k = near.get(id); if (k) { w += k; n++; lands.add(id.slice(0, 2)); } }
      if (n < 3) continue;
      out.push({ g, n, lands: lands.size, s: w / tot * Math.log(1 + T.rows.length / ids.length) * Math.sqrt(lands.size) });
    }
    return { own, out: out.sort((a, b) => b.s - a.s) };
  }
  const flag = iso => countryName(iso);
  function listHTML(q, items) {
    return `<ol class="tw-list">${items.map(x => `<li><a class="row" href="#${esc(x.r.id)}"><span class="tw-dot" style="--d:${Math.min(1, x.d / 2.6).toFixed(2)}"></span><span class="row-name">${esc(x.r.name)}<small>${esc(flag(x.r.country))} · ${esc(gap(q, x.r, warm))}</small></span><span class="row-meta">${WORD(x.d)}</span></a></li>`).join('')}</ol>`;
  }
  function results(q, el) {
    const list = rank(q, warm), top = overseas(q, list, 6), near = nearby(q, list, 5), best = [...top, ...near].sort((a, b) => a.d - b.d);
    const g = grapesOf(q, list), name = id => (D.grapes.find(x => x.id === id) || {}).name;
    const fresh = g.out.filter(x => !g.own.has(x.g) && name(x.g)).slice(0, 6);
    const close = list.filter(x => x.d < 1).length;
    const home = list.filter(x => x.r.country === q.country).slice(0, 4);
    const at = x => `<b>${esc(x.r.name)}</b>, ${esc(flag(x.r.country))}`;
    const lead = !best.length || best[0].d >= 1.6 ? `Nothing abroad is a true match${warm ? ` at ${warm.toFixed(1)}° warmer` : ''}. These are the nearest, and they are not very near.`
      : `${warm ? `${warm.toFixed(1)}° warmer, ${esc(q.name)} would match` : `${esc(q.name)} matches`} ${at(best[0])}${top.length && top[0] !== best[0] ? `. Across the ocean, the nearest is ${at(top[0])}${top[0].d >= 1.6 ? ', and only loosely' : ''}` : ''}. ${close ? `${close} of ${T.rows.length.toLocaleString('en')} appellations sit within one ordinary vintage's swing of it.` : ''}`;
    el.innerHTML = `<p class="tw-sum" role="status">${lead}</p>
      ${top.length ? H.sec('Across the ocean') + listHTML(q, top) : ''}
      ${near.length ? H.sec('Closer to home') + listHTML(q, near) : ''}
      ${fresh.length ? `${H.sec(`Grapes its twins grow${g.own.size ? ', and it does not' : ''}`)}<ul class="chips">${fresh.map(x => `<li><a class="chip" href="#grape-${esc(x.g)}">${esc(name(x.g))} <small>${x.n} places</small></a></li>`).join('')}</ul><p class="note">Ranked by how much these climates favour the grape over everywhere else. Weather would allow them; the wine law here may not.</p>` : ''}
      ${home.length ? H.sec('In the same country') + listHTML(q, home) : ''}`;
    paint(q, list, [...top.slice(0, 4), ...near.slice(0, 2)]);
  }
  const FAMOUS = ['fr-chablis', 'it-barolo', 'us-napa-valley', 'de-mosel', 'nz-marlborough', 'es-rioja', 'fr-champagne', 'ar-mendoza', 'fr-chateauneuf-du-pape', 'pt-douro', 'us-willamette-valley', 'fr-sancerre'];
  async function render(el, { arg }) {
    const me = ++token;
    el.innerHTML = `<div class="head"><p class="eyebrow">Climate twins</p><h2 class="title">Reading the weather</h2></div>`;
    await load();
    if (me !== token) return;
    if (!arg) {
      clear();
      el.innerHTML = `<div class="head"><p class="eyebrow">Explore</p><h2 class="title">Climate twins</h2><p class="tagline">Somewhere on another continent has the same summers as your favourite wine.</p></div>
        <p class="note">Start from a place below, or open any appellation and choose Climate twins.</p>
        <ul class="chips">${FAMOUS.filter(id => T.by.has(id)).map(id => `<li><a class="chip" href="#twins-${id}">${esc(T.by.get(id).name)}</a></li>`).join('')}</ul>`;
      return;
    }
    const need = [APP.loadGlobals()];
    if (!T.by.has(arg)) need.push(APP.loadIndex());
    await Promise.race([Promise.all(need), VM.util.sleep(5000)]);
    if (map && !D.countriesLoaded) await Promise.race([COUNTRIES_READY, VM.util.sleep(9000)]);   /* names, and the layers the twins replace */
    if (me !== token) return;
    const q = rowFor(arg);
    if (!q) { el.innerHTML = `<div class="head"><p class="eyebrow">Climate twins</p><h2 class="title">No climate record here</h2></div><p class="note">This place has no boundary to average the weather over. Try the appellation around it.</p>`; clear(); return; }
    warm = 0; cur = q;
    el.innerHTML = `<div class="head"><p class="eyebrow">Climate twins</p><h2 class="title">Where else is like ${esc(q.name)}?</h2></div>
      ${H.ledger([{ k: 'Growing season', v: q.gst.toFixed(1) + ' °C' }, { k: 'Rain in season', v: q.gsp + ' mm' }, { k: 'Day to night', v: q.dtr.toFixed(1) + '°' }])}
      <div class="tw-warm"><label for="tw-w">If it warmed by <b class="mono" id="tw-v">0.0°</b></label><input type="range" class="vm-range" id="tw-w" min="0" max="4" step="0.5" value="0"></div>
      <div class="tw-key" aria-hidden="true"><span>Same climate</span><i></i><span>Different</span></div>
      <div id="tw-out"></div>
      <div class="btn-row"><a class="btn small ghost" href="#${esc(q.id)}">Open ${esc(q.name)}</a></div>
      ${MOUNT(q) ? `<p class="note"><b>Read this one loosely.</b> ${esc(q.name)} spans ${q.er.toLocaleString('en')} m of height, so its average blends valley floors with cooler, wetter high ground where few vines grow.</p>` : ''}
      <p class="note">Closeness weighs growing-season warmth, rain in and out of season, day-to-night range and how sharply summer peaks. One unit is the usual gap between two vintages at the starting place. Averages cover the whole appellation, so slopes and cold corners are smoothed over, and soil is not part of it. The warming slider moves temperature only and leaves rain as it is.</p>`;
    const out = el.querySelector('#tw-out');
    results(q, out);
    let raf = 0;
    el.querySelector('#tw-w').addEventListener('input', e => {
      warm = +e.target.value; el.querySelector('#tw-v').textContent = (warm ? '+' : '') + warm.toFixed(1) + '°';
      if (!raf) raf = requestAnimationFrame(() => { raf = 0; if (cur === q) results(q, out); });
    });
    if (map) { stopSpin(); setSel(null); selectCountry(null); move({ center: [q.lp[0], Math.max(-25, Math.min(38, q.lp[1] * 0.7))], zoom: isPhone() ? 0.75 : 1.9 }, { maxDuration: 1800 }); }
  }
  VM.panel.register('twins', { title: 'Climate twins', crumb: 'Explore', snap: 'half', prefix: true, render });
  VM.on('view', v => { if (v.id !== 'twins') clear(); });
  VM.on('panel:close', clear);
  VM.on('profile:open', clear);
  VM.on('theme', () => { if (ST.on && cur) { const l = rank(cur, warm); paint(cur, l, [...overseas(cur, l, 4), ...nearby(cur, l, 2)]); } });

  /* ---------- on profiles ---------- */
  VM.panel.addSection(['appellation'], async (el, e) => {
    await load();
    if (!D.byId.has(e.id) && !T.by.has(e.id)) await APP.loadIndex();
    const q = rowFor(e.id);
    if (!q) return false;
    const w0 = warm; warm = 0;
    const all = rank(q, 0), top = [...nearby(q, all, 1), ...overseas(q, all, 2)].sort((a, b) => a.d - b.d);
    const html = listHTML(q, top);
    warm = w0;
    el.innerHTML = H.sec('Climate twins') + `<p class="note">${q.id !== e.id ? `Using the climate of ${esc(q.name)}. ` : ''}The nearest match abroad, and the nearest across the ocean.${MOUNT(q) ? ' This zone is mountainous, so take its averages loosely.' : ''}</p>` + html +
      `<div class="btn-row"><a class="btn small" href="#twins-${esc(q.id)}">See them on the globe</a></div>`;
  }, { id: 'twins', slot: 'mid', order: 34 });

  VM.twins = { load, rank: async (id, dT = 0) => { await load(); const q = rowFor(id); return q ? rank(q, dT) : []; }, abroad: async (id, n = 6, dT = 0) => { await load(); const q = rowFor(id); return q ? abroad(q, rank(q, dT), n) : []; } };
})();
