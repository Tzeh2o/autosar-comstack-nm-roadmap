/* ==========================================================================
   AUTOSAR ComStack & NM Roadmap — site script
   Builds the shared chrome (sidebar, topbar, pager, on-page TOC, footer),
   tracks learning progress (localStorage), theme switching and a tiny
   syntax highlighter for C / Python / shell snippets.
   Works from file:// — no server, no build step, no dependencies.
   ========================================================================== */
(function () {
  'use strict';

  /* ---- Single source of truth for navigation -------------------------- */
  var NAV = [
    { id: 'p1', title: 'Phase 1 · Foundations', items: [
      { n: '01', t: 'Prerequisites: C, Embedded & CAN', h: 'docs/01-foundations/01-prerequisites.html' },
      { n: '02', t: 'AUTOSAR & Layered Architecture', h: 'docs/01-foundations/02-autosar-architecture.html' },
      { n: '03', t: 'SWC, Ports, Interfaces & RTE', h: 'docs/01-foundations/03-swc-rte.html' },
      { n: '04', t: 'BSW, MCAL & Complex Drivers', h: 'docs/01-foundations/04-bsw-mcal-cdd.html' },
      { n: '05', t: 'Methodology, ARXML & Tools', h: 'docs/01-foundations/05-methodology-arxml.html' }
    ]},
    { id: 'p2', title: 'Phase 2 · Communication Stack', items: [
      { n: '06', t: 'ComStack Big Picture', h: 'docs/02-comstack/06-comstack-overview.html' },
      { n: '07', t: 'CAN Driver, CanIf & CanTrcv', h: 'docs/02-comstack/07-can-canif.html' },
      { n: '08', t: 'PDU Router (PduR)', h: 'docs/02-comstack/08-pdur.html' },
      { n: '09', t: 'COM Module', h: 'docs/02-comstack/09-com.html' },
      { n: '10', t: 'CanTp & the Diagnostic Path', h: 'docs/02-comstack/10-cantp.html' },
      { n: '11', t: 'LIN, FlexRay & Ethernet Stacks', h: 'docs/02-comstack/11-lin-fr-eth.html' },
      { n: '12', t: 'Advanced: IpduM, SecOC, E2E', h: 'docs/02-comstack/12-advanced-com.html' }
    ]},
    { id: 'p3', title: 'Phase 3 · Network Management', items: [
      { n: '13', t: 'Mode Management & NM Concepts', h: 'docs/03-network-management/13-nm-concepts.html' },
      { n: '14', t: 'ComM — Communication Manager', h: 'docs/03-network-management/14-comm.html' },
      { n: '15', t: 'CanNm & the Nm Interface', h: 'docs/03-network-management/15-cannm.html' },
      { n: '16', t: 'CanSM, Bus-Off & Wake-up', h: 'docs/03-network-management/16-cansm-wakeup.html' },
      { n: '17', t: 'Partial Networking', h: 'docs/03-network-management/17-partial-networking.html' }
    ]},
    { id: 'p4', title: 'Phase 4 · Practice', items: [
      { n: '18', t: 'Configuration Workflow', h: 'docs/04-practice/18-configuration.html' },
      { n: '19', t: 'Debugging, Testing & Pitfalls', h: 'docs/04-practice/19-debugging.html' },
      { n: '20', t: 'Hands-on Labs & Interview Prep', h: 'docs/04-practice/20-labs.html' }
    ]},
    { id: 'p5', title: 'Phase 5 · Senior Network Management', items: [
      { n: '21', t: 'NM Architecture & Concept Design', h: 'docs/05-senior-nm/21-nm-architecture.html' },
      { n: '22', t: 'NM Coordinator & Coordinated Shutdown', h: 'docs/05-senior-nm/22-nm-coordinator.html' },
      { n: '23', t: 'NM Timing Analysis & Parameters', h: 'docs/05-senior-nm/23-nm-timing.html' },
      { n: '24', t: 'Ethernet NM, TC10 & Advanced PN', h: 'docs/05-senior-nm/24-ethernet-pn.html' },
      { n: '25', t: 'Robustness, Field Issues & Validation', h: 'docs/05-senior-nm/25-robustness-validation.html' }
    ]},
    { id: 'ap', title: 'Appendix', items: [
      { n: 'A', t: 'Glossary', h: 'docs/appendix/glossary.html' },
      { n: 'B', t: 'Resources & Specifications', h: 'docs/appendix/resources.html' }
    ]}
  ];
  window.ROADMAP_NAV = NAV;

  var body = document.body;
  /* Page settings live on <body> (chapter pages) or on the first element that
     carries them (the published start page, whose <body> is supplied by the host). */
  var cfgEl = document.querySelector('[data-page]') || body;
  var ROOT = cfgEl.getAttribute('data-root') || '';
  var PAGE = cfgEl.getAttribute('data-page') || '';
  var FLAT = [];
  NAV.forEach(function (ph) { ph.items.forEach(function (it) { it.phase = ph; FLAT.push(it); }); });
  var CHAPTERS = FLAT.filter(function (it) { return /^\d+$/.test(it.n); });
  var current = null;
  FLAT.forEach(function (it) { if (it.n === PAGE) current = it; });

  /* ---- Safe storage ---------------------------------------------------- */
  var store = {
    get: function (k, d) { try { var v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } }
  };
  var done = store.get('ar-done', []);
  if (!Array.isArray(done)) done = [];
  function isDone(n) { return done.indexOf(n) !== -1; }

  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (html !== undefined) e.innerHTML = html;
    return e;
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  var ICON = {
    logo: '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="8.5" y="14" width="7" height="7" rx="1.5"/><path d="M6.5 10v2h11v-2M12 12v2"/></svg>',
    menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg>',
    sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    top: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>',
    home: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>',
    focus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4"/></svg>'
  };

  /* First chapter not yet marked as complete (the one to study next) */
  function nextChapter() {
    for (var i = 0; i < CHAPTERS.length; i++) { if (!isDone(CHAPTERS[i].n)) return CHAPTERS[i]; }
    return null;
  }

  /* ---- Sidebar ---------------------------------------------------------- */
  function buildSidebar() {
    var sb = document.getElementById('sidebar');
    if (!sb) return;
    var collapsed = store.get('ar-collapsed', {});
    var h = '';
    h += '<a class="sb-brand" href="' + ROOT + 'index.html"><span class="sb-logo">' + ICON.logo + '</span>' +
         '<span><span class="sb-title">AUTOSAR ComStack<br>&amp; NM Roadmap</span><br><span class="sb-sub">Classic Platform · R4.x / R2x-11</span></span></a>';
    h += '<div class="sb-search"><input type="search" id="sb-filter" placeholder="Filter chapters…" aria-label="Filter chapters"></div>';
    h += '<nav class="sb-nav" aria-label="Chapters">';
    h += '<a class="sb-home' + (PAGE === 'home' ? ' active' : '') + '" href="' + ROOT + 'index.html">' + ICON.home + ' Overview &amp; Contents</a>';
    /* Only the phase you are in (or, on the start page, the phase of your next
       chapter) is open by default; phases you open or close yourself are remembered. */
    var upNext = nextChapter();
    NAV.forEach(function (ph) {
      var isCur = current ? current.phase === ph : !!(upNext && upNext.phase === ph);
      var col = Object.prototype.hasOwnProperty.call(collapsed, ph.id) ? (collapsed[ph.id] && !isCur) : !isCur;
      var cnt = ph.items.filter(function (i) { return isDone(i.n); }).length;
      h += '<div class="sb-phase' + (col ? ' collapsed' : '') + '" data-phase="' + ph.id + '">';
      h += '<button class="sb-phase-btn" type="button">' + esc(ph.title) +
           (ph.id !== 'ap' ? ' <span class="sb-phase-count">' + cnt + '/' + ph.items.length + '</span>' : '') +
           '<span class="chev" aria-hidden="true"></span></button><ul class="sb-list">';
      ph.items.forEach(function (it) {
        var cls = 'sb-link' + (it === current ? ' active' : '') + (isDone(it.n) ? ' done' : '');
        h += '<li><a class="' + cls + '" href="' + ROOT + it.h + '" data-t="' + esc(it.t.toLowerCase()) + '">' +
             '<span class="sb-num"><span>' + it.n + '</span></span><span>' + esc(it.t) + '</span></a></li>';
      });
      h += '</ul></div>';
    });
    h += '</nav>';
    var pct = Math.round(100 * CHAPTERS.filter(function (c) { return isDone(c.n); }).length / CHAPTERS.length);
    h += '<div class="sb-footer"><div class="sb-progress-label"><span>Your progress</span><strong id="sb-pct">' + pct + '%</strong></div>' +
         '<div class="progress-bar"><span id="sb-bar" style="width:' + pct + '%"></span></div></div>';
    sb.innerHTML = h;

    sb.querySelectorAll('.sb-phase-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var p = btn.parentNode; p.classList.toggle('collapsed');
        var c = store.get('ar-collapsed', {}); c[p.getAttribute('data-phase')] = p.classList.contains('collapsed'); store.set('ar-collapsed', c);
      });
    });
    var f = document.getElementById('sb-filter');
    f.addEventListener('input', function () {
      var q = f.value.trim().toLowerCase();
      sb.querySelectorAll('.sb-phase').forEach(function (p) {
        var any = false;
        p.querySelectorAll('.sb-link').forEach(function (a) {
          var hit = !q || a.getAttribute('data-t').indexOf(q) !== -1 || a.textContent.toLowerCase().indexOf(q) !== -1;
          a.parentNode.style.display = hit ? '' : 'none'; if (hit) any = true;
        });
        p.style.display = any ? '' : 'none';
        if (q) p.classList.remove('collapsed');
      });
    });
    var active = sb.querySelector('.sb-link.active');
    if (active) {
      var off = active.getBoundingClientRect().top - sb.getBoundingClientRect().top + sb.scrollTop;
      if (off > sb.clientHeight * 0.6) sb.scrollTop = off - sb.clientHeight / 2;
    }
  }

  /* ---- Topbar ----------------------------------------------------------- */
  function buildTopbar() {
    var tb = document.getElementById('topbar');
    if (!tb) return;
    var crumbs = '<a href="' + ROOT + 'index.html">Roadmap</a>';
    if (current) {
      crumbs += '<span class="sep">/</span><span>' + esc(current.phase.title.replace(/^.*· /, '')) + '</span>' +
                '<span class="sep">/</span><span class="cur">' + (/^\d+$/.test(current.n) ? current.n + ' · ' : '') + esc(current.t) + '</span>';
    } else {
      crumbs += '<span class="sep">/</span><span class="cur">Overview &amp; Contents</span>';
    }
    tb.innerHTML = '<button class="icon-btn menu-btn" type="button" aria-label="Open navigation">' + ICON.menu + '</button>' +
      '<div class="crumbs">' + crumbs + '</div>' +
      '<div class="topbar-actions">' +
      '<button class="icon-btn focus-btn" id="focus-btn" type="button" aria-label="Focus mode: hide the side panels" title="Focus mode (F)">' + ICON.focus + '</button>' +
      '<button class="icon-btn" id="theme-btn" type="button" aria-label="Toggle dark mode" title="Light / dark"></button>' +
      '<button class="icon-btn" id="top-btn" type="button" aria-label="Back to top" title="Back to top">' + ICON.top + '</button></div>' +
      '<span class="read-progress" id="read-progress"></span>';
    tb.querySelector('.menu-btn').addEventListener('click', function () { body.classList.toggle('nav-open'); });
    document.getElementById('focus-btn').addEventListener('click', function () { setFocus(!body.classList.contains('focus')); });
    var ov = document.querySelector('.sidebar-overlay');
    if (ov) ov.addEventListener('click', function () { body.classList.remove('nav-open'); });
    document.getElementById('top-btn').addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });

    var tbtn = document.getElementById('theme-btn');
    function isDark() {
      var t = document.documentElement.getAttribute('data-theme');
      if (t) return t === 'dark';
      return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    }
    function paint() { tbtn.innerHTML = isDark() ? ICON.sun : ICON.moon; }
    tbtn.addEventListener('click', function () {
      var next = isDark() ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      try { localStorage.setItem('ar-theme', next); } catch (e) { }
      paint();
    });
    paint();
  }

  /* ---- Headings: ids + anchors; right-hand TOC with scroll-spy ---------- */
  function slug(s) { return s.toLowerCase().replace(/<[^>]+>/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60); }
  function buildToc() {
    var main = document.getElementById('content');
    if (!main) return;
    var heads = main.querySelectorAll('h2, h3');
    var used = {};
    heads.forEach(function (hd) {
      if (!hd.id) { var s = slug(hd.textContent) || 'section'; while (used[s]) s += '-x'; hd.id = s; }
      used[hd.id] = true;
      var a = el('a', { 'class': 'heading-anchor', href: '#' + hd.id, 'aria-label': 'Link to section' }, '#');
      hd.appendChild(a);
    });
    var toc = document.getElementById('toc');
    if (!toc) return;
    var links = [];
    /* Keep the outline short: main sections only */
    heads = Array.prototype.filter.call(main.querySelectorAll('h2'), function (hd) { return !hd.closest('.takeaways, .complete-card'); });
    var h = '<p class="toc-title">On this page</p><ul>';
    heads.forEach(function (hd) {
      var txt = hd.textContent.replace(/#$/, '').trim();
      h += '<li><a class="lvl2" href="#' + hd.id + '">' + esc(txt) + '</a></li>';
    });
    h += '</ul>';
    toc.innerHTML = h;
    links = Array.prototype.slice.call(toc.querySelectorAll(':scope > ul a'));
    if (!('IntersectionObserver' in window) || !links.length) return;
    var map = {};
    links.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var visible = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { visible[en.target.id] = en.isIntersecting; });
      var first = null;
      for (var i = 0; i < heads.length; i++) { if (visible[heads[i].id]) { first = heads[i].id; break; } }
      if (first && map[first]) { links.forEach(function (a) { a.classList.remove('active'); }); map[first].classList.add('active'); }
    }, { rootMargin: '-70px 0px -65% 0px' });
    heads.forEach(function (hd) { io.observe(hd); });
  }

  /* ---- Pager + completion card + footer --------------------------------- */
  function buildPager() {
    var pg = document.getElementById('pager');
    if (!pg || !current) return;
    var i = FLAT.indexOf(current);
    var prev = FLAT[i - 1], next = FLAT[i + 1];
    var h = '';
    if (prev) h += '<a class="prev" href="' + ROOT + prev.h + '"><span class="dir">&larr; Previous</span><span class="ttl">' + (/^\d+$/.test(prev.n) ? prev.n + ' · ' : '') + esc(prev.t) + '</span></a>';
    else h += '<a class="prev" href="' + ROOT + 'index.html"><span class="dir">&larr; Back</span><span class="ttl">Overview &amp; Contents</span></a>';
    if (next) h += '<a class="next" href="' + ROOT + next.h + '"><span class="dir">Next &rarr;</span><span class="ttl">' + (/^\d+$/.test(next.n) ? next.n + ' · ' : '') + esc(next.t) + '</span></a>';
    pg.innerHTML = h;
  }
  function buildComplete() {
    var main = document.getElementById('content');
    if (!main || !current || !/^\d+$/.test(current.n)) return;
    var card = el('div', { 'class': 'complete-card' });
    function paint() {
      var d = isDone(current.n);
      card.innerHTML = '<p>' + (d ? '<strong>Nice work!</strong> This chapter is marked as completed.' : 'Finished the chapter and answered the self-check questions? Track it in your progress.') + '</p>' +
        '<button type="button" class="btn ' + (d ? 'done' : '') + '">' + (d ? '&#10003; Completed' : 'Mark chapter as complete') + '</button>';
      card.querySelector('button').addEventListener('click', function () {
        if (isDone(current.n)) done = done.filter(function (x) { return x !== current.n; }); else done.push(current.n);
        store.set('ar-done', done); paint(); refreshProgress();
      });
    }
    paint();
    main.appendChild(card);
  }
  function refreshProgress() {
    var pct = Math.round(100 * CHAPTERS.filter(function (c) { return isDone(c.n); }).length / CHAPTERS.length);
    var p = document.getElementById('sb-pct'), b = document.getElementById('sb-bar');
    if (p) p.textContent = pct + '%';
    if (b) b.style.width = pct + '%';
    document.querySelectorAll('.sb-link').forEach(function (a) {
      var n = a.querySelector('.sb-num span').textContent;
      a.classList.toggle('done', isDone(n));
    });
    document.querySelectorAll('.sb-phase').forEach(function (p2) {
      var c = p2.querySelector('.sb-phase-count');
      if (!c) return;
      var total = p2.querySelectorAll('.sb-link').length, d = p2.querySelectorAll('.sb-link.done').length;
      c.textContent = d + '/' + total;
    });
    var hp = document.getElementById('home-progress');
    if (hp) { hp.querySelector('span').style.width = pct + '%'; }
    var ht = document.getElementById('home-progress-text');
    if (ht) ht.textContent = CHAPTERS.filter(function (c) { return isDone(c.n); }).length + ' of ' + CHAPTERS.length + ' chapters completed (' + pct + '%)';
    document.querySelectorAll('[data-done-for]').forEach(function (m) { m.style.display = isDone(m.getAttribute('data-done-for')) ? '' : 'none'; });
  }
  function buildFooter() {
    var ft = document.getElementById('footer');
    if (!ft) return;
    ft.innerHTML = '<span>AUTOSAR ComStack &amp; Network Management — Learning Roadmap</span>' +
      '<span>Educational material · AUTOSAR® is a registered trademark of the AUTOSAR partnership · Always verify details against the SWS of your release</span>';
  }

  /* ---- Tiny syntax highlighter (C / Python / shell / ARXML) ------------- */
  var LANGS = {
    c: { kw: /^(if|else|for|while|do|switch|case|default|break|continue|return|static|const|volatile|extern|struct|union|enum|typedef|sizeof|void|inline|define|include|ifdef|ifndef|endif|FUNC|P2VAR|P2CONST|VAR|CONST)$/,
         ty: /^(u?int(8|16|32|64)(_t)?|char|int|long|short|unsigned|signed|float|double|bool|boolean|Std_ReturnType|PduIdType|PduInfoType|PduLengthType|Can_PduType|Can_HwType|BufReq_ReturnType|ComM_ModeType|Nm_StateType|Nm_ModeType|NetworkHandleType|ComM_UserHandleType|Com_SignalIdType|Can_IdType|size_t|TRUE|FALSE|E_OK|E_NOT_OK|NULL_PTR|NULL)$/ },
    py: { kw: /^(def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|pass|break|continue|lambda|None|True|False|self|yield|global|is|assert)$/,
          ty: /^(int|str|bytes|bytearray|list|dict|tuple|float|bool|print|range|len|enumerate|isinstance|super|object)$/ },
    sh: { kw: /^(sudo|ip|link|add|set|up|type|dev|modprobe|candump|cansend|cangen|pip|python|python3|echo|cd|export)$/, ty: /^$/ }
  };
  function highlight(code, lang) {
    var L = LANGS[lang];
    var src = code.textContent;
    var re = lang === 'py' || lang === 'sh'
      ? /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(\b0x[0-9a-fA-F]+\b|\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)(\s*\()?/g
      : /(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(\b0x[0-9a-fA-F]+[uUlL]*\b|\b\d+(?:\.\d+)?[uUlLfF]*\b)|(#?[A-Za-z_][A-Za-z0-9_]*)(\s*\()?/g;
    var out = '', last = 0, m;
    while ((m = re.exec(src)) !== null) {
      out += esc(src.slice(last, m.index));
      if (m[1]) out += '<span class="tok-com">' + esc(m[1]) + '</span>';
      else if (m[2]) out += '<span class="tok-str">' + esc(m[2]) + '</span>';
      else if (m[3]) out += '<span class="tok-num">' + esc(m[3]) + '</span>';
      else if (m[4]) {
        var w = m[4], bare = w.replace(/^#/, '');
        if (L.kw.test(bare)) out += '<span class="tok-kw">' + esc(w) + '</span>';
        else if (L.ty.test(bare)) out += '<span class="tok-ty">' + esc(w) + '</span>';
        else if (m[5]) out += '<span class="tok-fn">' + esc(w) + '</span>';
        else out += esc(w);
        if (m[5]) out += esc(m[5]);
      }
      last = re.lastIndex;
    }
    out += esc(src.slice(last));
    code.innerHTML = out;
  }
  function highlightAll() {
    document.querySelectorAll('pre[data-lang] code').forEach(function (c) {
      var l = c.parentNode.getAttribute('data-lang').toLowerCase();
      var key = l === 'python' ? 'py' : (l === 'bash' || l === 'shell') ? 'sh' : (l === 'c' ? 'c' : null);
      if (key) highlight(c, key);
    });
  }

  /* ---- Click-to-enlarge for schemas -------------------------------------- */
  function closeZoom() { var z = document.querySelector('.fig-zoom'); if (z) z.remove(); }
  function enableFigureZoom() {
    document.querySelectorAll('figure.figure svg').forEach(function (svg) {
      svg.setAttribute('title', 'Click to enlarge');
      svg.addEventListener('click', function (e) {
        if (e.target.closest && e.target.closest('a')) return;      // let links in the map work
        var fig = svg.closest('figure');
        var ov = el('div', { 'class': 'fig-zoom', role: 'dialog', 'aria-label': 'Enlarged schema' });
        var inner = el('div', { 'class': 'fz-inner' });
        inner.appendChild(svg.cloneNode(true));
        var cap = fig && fig.querySelector('figcaption');
        if (cap) inner.appendChild(el('div', { 'class': 'fz-cap' }, cap.innerHTML));
        ov.appendChild(el('div', { 'class': 'fz-hint' }, 'Click or press Esc to close'));
        ov.appendChild(inner);
        ov.addEventListener('click', function (ev) { if (!ev.target.closest('a')) closeZoom(); });
        document.body.appendChild(ov);
      });
    });
  }

  /* ---- Focus mode, reading progress, "continue" button ------------------- */
  function setFocus(on) {
    body.classList.toggle('focus', !!on);
    var b = document.getElementById('focus-btn');
    if (b) { b.classList.toggle('on', !!on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); }
    store.set('ar-focus', !!on);
  }
  function trackReading() {
    var bar = document.getElementById('read-progress');
    if (!bar) return;
    function update() {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = (max > 0 ? Math.min(100, window.scrollY / max * 100) : 0) + '%';
    }
    window.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    update();
  }
  function buildContinue() {
    var b = document.getElementById('continue-btn');
    if (!b) return;
    var nx = nextChapter();
    var started = CHAPTERS.some(function (c) { return isDone(c.n); });
    if (!nx) { b.textContent = 'All chapters completed — review Phase 5 →'; b.href = ROOT + CHAPTERS[CHAPTERS.length - 1].h; return; }
    b.href = ROOT + nx.h;
    b.textContent = (started ? 'Continue with ' : 'Start with ') + nx.n + ' · ' + nx.t + ' →';
  }

  /* ---- Boot ------------------------------------------------------------- */
  function boot() {
    setFocus(store.get('ar-focus', false));
    enableFigureZoom();
    buildSidebar();
    buildTopbar();
    buildToc();
    buildPager();
    buildComplete();
    buildFooter();
    highlightAll();
    refreshProgress();
    setFocus(store.get('ar-focus', false));   /* again, now that the topbar button exists */
    trackReading();
    buildContinue();
    document.addEventListener('keydown', function (e) {
      var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
      if (e.key === 'Escape') { body.classList.remove('nav-open'); closeZoom(); }
      if ((e.key === 'f' || e.key === 'F') && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) setFocus(!body.classList.contains('focus'));
      if (e.key === '/' && !typing) {
        var f = document.getElementById('sb-filter'); if (f) { e.preventDefault(); body.classList.add('nav-open'); f.focus(); }
      }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
