/* modules/10_shell.js: the app frame. The "All tools" page behind More, pictures that retry, fade in and fail
   gracefully. The tab bar itself is built by layoutNav() in vm.js. */
(() => {
  'use strict';
  if (!window.VM || !VM.panel) return;
  const esc = VM.util.esc;

  /* ---------- all tools ---------- */
  const GROUPS = [
    ['Explore', [
      ['twins', 'Climate twins', 'Pick a place and see where else on earth has its weather'],
      ['filter', 'Filter', 'Narrow the map by grape, climate and terrain'],
      ['compare', 'Compare', 'Up to three places, side by side'],
      ['sunlight', 'Sunlight', 'Where the sun falls on a slope, by date and hour'],
      ['journeys', 'River journeys', 'Fly the Rhône, the Douro, the Mosel and more']
    ]],
    ['Learn', [
      ['paths', 'Paths', 'Guided tours, a stop at a time'],
      ['academy', 'Academy', 'Stories to read, and a sommelier course'],
      ['study', 'Study', 'Map quizzes, flashcards, tasting trainer'],
      ['timeline', 'Timeline', 'Nine thousand years of wine']
    ]],
    ['Your bottles', [
      ['journal', 'Cellar', 'Bottles, notes and lists'],
      ['ageing', 'Ageing', 'When to open a bottle']
    ]],
    ['Reference', [
      ['grapes', 'Grapes', 'Varieties, and where each one grows'],
      ['lexicon', 'Lexicon', 'The words on labels, explained'],
      ['layers', 'Layers', 'Choose what the map shows'],
      ['about', 'About', 'Sources, licences and method']
    ]]
  ];
  VM.panel.register('tools', {
    title: 'All tools', crumb: 'Menu', snap: 'full',
    render(el) {
      const extra = new Map(VMX.navItems.map(i => [i.id, i]));
      const known = new Set(GROUPS.flatMap(g => g[1].map(x => x[0])));
      const have = id => VMX.views.has(id) || extra.has(id) || ['timeline', 'grapes', 'lexicon', 'layers', 'about'].includes(id);
      const rest = VMX.navItems.filter(i => !known.has(i.id)).map(i => [i.id, i.label, i.title || '']);
      const groups = GROUPS.concat(rest.length ? [['More', rest]] : []);
      el.innerHTML = `<div class="head"><p class="eyebrow">Vitis Mundi</p><h2 class="title">All tools</h2></div>` +
        groups.map(([t, items]) => {
          const li = items.filter(x => have(x[0])).map(([id, l, d]) => `<li><button type="button" class="tl" data-tool="${esc(id)}"><b>${esc(l)}</b><span>${esc(d)}</span></button></li>`).join('');
          return li ? `<section class="tl-g"><h3 class="sec">${esc(t)}</h3><ul class="tl-l">${li}</ul></section>` : '';
        }).join('');
      el.querySelectorAll('[data-tool]').forEach(b => b.addEventListener('click', e => {
        const it = extra.get(b.dataset.tool);
        if (it && it.onClick) { it.onClick(e); return; }
        APP._opts = {}; APP.nav(b.dataset.tool);
      }));
    }
  });

  /* ---------- pictures ---------- */
  const BLANK = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
  const ours = t => t && t.tagName === 'IMG' && t.closest('#sheet-body');
  document.addEventListener('load', e => { if (ours(e.target) && e.target.src !== BLANK) e.target.classList.add('in'); }, true);
  /* the first failure is usually Wikimedia asking for a pause: try once more before giving up */
  document.addEventListener('error', e => {
    const t = e.target;
    if (!ours(t) || !/^https?:/.test(t.src)) return;
    if (t.dataset.tried !== t.src) {
      e.stopImmediatePropagation();
      const src = t.src; t.dataset.tried = src; t.src = BLANK;
      setTimeout(() => { if (t.src === BLANK) t.src = src; }, 1500 + Math.random() * 1500);
      return;
    }
    if (t.matches('.gd-cover, .gd-hero')) { e.stopImmediatePropagation(); const d = document.createElement('div'); d.className = t.className + ' img-ph'; t.replaceWith(d); }
  }, true);

  /* ---------- share: the place's own page, which carries a picture and a description into any chat ---------- */
  const SHARE_IC = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3.5M7.8 7.4 12 3.2l4.2 4.2M6 11H4.8v9.2h14.4V11H18"/></svg>';
  function shareUrl(e) {
    const home = 'https://vitismundi.app/', id = e.id;
    if (e.type === 'grape') return home + 'grape/' + id.replace(/^grape-/, '') + '/';
    if (e.type === 'region' || e.type === 'country') return home + 'wine/' + id + '/';
    const a = D.byId.get(id);
    if (e.type === 'appellation' && a && !a.fine) return home + 'wine/' + id + '/';
    return home + '#' + id;
  }
  VM.panel.addSection(['appellation', 'site', 'region', 'country', 'grape'], async (el, e) => {
    el.innerHTML = `<button type="button" class="btn small ghost" data-share>${SHARE_IC} Share</button>`;
    el.firstChild.addEventListener('click', async () => {
      const url = shareUrl(e), title = document.querySelector('#sheet-body .title')?.textContent || 'Vitis Mundi';
      if (navigator.share && matchMedia('(pointer: coarse)').matches) { try { await navigator.share({ title, url }); } catch (err) { /* closed */ } return; }
      try { await navigator.clipboard.writeText(url); VM.toast('Link copied'); } catch (err) { VM.toast(url); }
    });
  }, { id: 'vm-share', slot: 'hero', order: 56 });

  /* ---------- long profiles: method notes fold away, and a bar jumps between sections ---------- */
  const body = document.getElementById('sheet-body'), jump = document.createElement('nav');
  jump.id = 'jump'; jump.hidden = true; jump.setAttribute('aria-label', 'Sections');
  body.before(jump);
  let heads = [], timer = 0, raf = 0, lock = 0;
  const label = h => (h.firstChild && h.firstChild.nodeType === 3 ? h.firstChild.nodeValue : h.textContent).replace(/\s*·\s*[\d,]+\s*$/, '').replace(/^Within .*/, 'Within').replace(/^Overlapping zones.*/, 'Overlaps').trim();
  function foldNotes() {
    for (const p of body.querySelectorAll('p.src')) {
      if (p.textContent.length < 170 || p.closest('details, [data-view], form, dialog')) continue;
      const d = document.createElement('details'); d.className = 'how';
      d.innerHTML = '<summary>Method and sources</summary>';
      p.replaceWith(d); d.appendChild(p);
    }
  }
  function build() {
    const prof = !APP.view && !!APP.cur;
    if (prof) foldNotes();
    heads = prof ? [...body.querySelectorAll('.sec')].filter(h => h.offsetParent) : [];
    if (heads.length < 5) { jump.hidden = true; heads = []; return; }
    const sig = heads.map(label).join('|');
    if (jump.dataset.sig !== sig) {
      jump.dataset.sig = sig;
      jump.innerHTML = '<button type="button" data-j="-1">Story</button>' + heads.map((h, i) => `<button type="button" data-j="${i}">${esc(label(h))}</button>`).join('');
    }
    jump.hidden = false;
    spy();
  }
  function spy() {
    if (!heads.length) return;
    const y = body.getBoundingClientRect().top + 60;
    let on = -1;
    heads.forEach((h, i) => { if (h.getBoundingClientRect().top <= y) on = i; });
    if (lock > performance.now()) return;
    mark(on);
  }
  function mark(on) {
    if (jump.dataset.on === String(on)) return;
    jump.dataset.on = on;
    for (const b of jump.children) b.toggleAttribute('aria-current', +b.dataset.j === on);
    const b = jump.children[on + 1];
    if (b) jump.scrollTo({ left: b.offsetLeft - 60, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }
  body.addEventListener('scroll', () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; spy(); }); }, { passive: true });
  new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(build, 140); }).observe(body, { childList: true, subtree: true });
  jump.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    const i = +b.dataset.j, h = heads[i];
    if (typeof isPhone === 'function' && isPhone() && $('#app').dataset.snap !== 'full') setSnap('full');
    lock = performance.now() + 700;
    delete jump.dataset.on; mark(i);
    body.scrollTo({ top: h ? body.scrollTop + h.getBoundingClientRect().top - body.getBoundingClientRect().top - 14 : 0, behavior: 'smooth' });
  });

  /* ---------- a place for today ---------- */
  const DKEY = 'daily:hide';
  async function daily() {
    if (location.hash.length > 1 || document.getElementById('gd-welcome') || document.getElementById('daily')) return;
    const now = new Date(), day = now.getFullYear() * 10000 + (now.getMonth() + 1) * 100 + now.getDate();
    if (VM.store.get(DKEY, 0) === day) return;
    const f = `data/daily/${now.getMonth() + 1}.json`;
    if (!has(f)) return;
    const list = await getJSON(f), t = list && list[now.getDate() - 1];
    if (!t || !$('#sheet').hidden || location.hash.length > 1) return;
    const d = document.createElement('div');
    d.id = 'daily'; d.className = 'gd-welcome daily';
    d.innerHTML = `<a class="dy-a" href="#${esc(t.id)}"><img alt="" src="${esc(t.img)}" loading="lazy"><span><small>Today's place · ${esc(t.cn)}</small><b>${esc(t.n)}</b><i>${esc(t.t)}</i></span></a>
      <button type="button" class="icon-btn" aria-label="Hide today's place"><svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 6l12 12M18 6 6 18"/></svg></button>`;
    d.querySelector('img').addEventListener('error', e => e.target.remove());
    d.querySelector('button').addEventListener('click', () => { VM.store.set(DKEY, day); d.remove(); });
    addEventListener('hashchange', () => d.remove(), { once: true });
    $('#app').appendChild(d);
  }
  VM.on('map:ready', () => setTimeout(() => requestIdle(daily, 800), 2600));
})();
