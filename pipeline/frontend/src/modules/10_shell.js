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
      ['academy', 'Academy', 'The sommelier course'],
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
})();
