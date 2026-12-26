'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const frame = $('#page'), stage = $('#stage'), holder = $('#holder'), shield = $('#shield');
let doc, sel = null, hover = null, editing = null, mode = 'select', width = 1200, scale = 1, drag = null, clip = null, sent = '', dom = '';
let loads = 0, history = [], pos = -1, ready = false, scrollKeep = 0, pending = null, keep = null;

const send = (t, data = {}) => { const h = window.webkit?.messageHandlers?.wf; if (h) h.postMessage(JSON.stringify({ t, ...data })); };

/* ---------- Laden und Speichern ---------- */
function load(html, base, live = {}, reset = false) {
  if (reset) { history = []; pos = -1; scrollKeep = 0; keep = null; }
  else if (doc) { scrollKeep = frame.contentWindow.scrollY; keep = sel && path(sel); }
  ready = false; sel = hover = editing = null; sent = html;
  if (!history.length || history[pos] !== html) push(html);
  let inject = (base ? `<base data-webify href="${base.replace(/"/g, '%22')}">` : '') +
    '<style data-webify>html{scroll-behavior:auto!important}[contenteditable]{outline:2px solid #7b4dff;cursor:text}</style>';
  const at = /<head[^>]*>/i.exec(html) || /<html[^>]*>/i.exec(html) || /<!doctype[^>]*>/i.exec(html);
  const i = at ? at.index + at[0].length : 0;
  const turn = ++loads, start = () => {
    if (turn !== loads) return;
    const d = frame.contentDocument;
    if (!d?.querySelector('style[data-webify]') || d.readyState === 'loading' || d === doc) return setTimeout(start, 30);
    doc = d; ready = true;
    for (const [href, text] of Object.entries(live)) {          // ungespeichertes CSS aus dem CSS-Reiter
      const l = [...doc.querySelectorAll('link')].find(x => x.getAttribute('href') === href);
      if (l) { l.setAttribute('data-wfoff', ''); l.media = 'not all'; const s = doc.createElement('style'); s.setAttribute('data-webify', ''); s.textContent = text; l.after(s); }
    }
    dom = serialize();      // Vergleichsstand: nur echte Aenderungen schreiben die Datei um
    frame.contentWindow.scrollTo(0, scrollKeep);
    select(keep && at_(keep)); layout(); list();
  };
  frame.srcdoc = html.slice(0, i) + inject + html.slice(i);
  setTimeout(start, 30);
}
function serialize() {
  if (!doc || !ready) return sent;
  const root = doc.documentElement.cloneNode(true);
  root.querySelectorAll('[data-webify]').forEach(n => n.remove());
  root.querySelectorAll('[contenteditable]').forEach(n => n.removeAttribute('contenteditable'));
  root.querySelectorAll('link[data-wfoff]').forEach(n => { n.removeAttribute('data-wfoff'); n.removeAttribute('media'); });
  let out = '';
  for (const n of doc.childNodes) {
    if (n.nodeType === 10) out += `<!DOCTYPE ${n.name}>\n`;
    else if (n.nodeType === 8) out += `<!--${n.data}-->\n`;
    else if (n === doc.documentElement) out += root.outerHTML + '\n';
  }
  return out;
}
function push(h) { history = history.slice(0, pos + 1); history.push(h); if (history.length > 80) history.shift(); pos = history.length - 1; }
function changed() {
  if (!ready) return;
  const h = serialize(); if (h === dom) return;
  dom = sent = h; push(h); send('change', { html: h }); list(); layout();
}
let soon; const changedSoon = () => { clearTimeout(soon); soon = setTimeout(changed, 400); };
/* Vor Speichern und Reiterwechsel: laufende Eingaben abschliessen. Unveraendert bleibt die Datei Zeichen fuer Zeichen. */
function get() { endEdit(); clearTimeout(soon); changed(); return sent; }
let base_ = null;
function step(d) {
  endEdit(); changed();
  const p = pos + d; if (p < 0 || p >= history.length) return;
  pos = p; const h = history[pos]; send('change', { html: h }); load(h, base_);
}

/* ---------- Geometrie ---------- */
function layout() {
  const W = stage.clientWidth, H = stage.clientHeight, z = $('#zoom').value;
  scale = z === 'fit' ? Math.min(1, (W - 20) / width) : +z;
  Object.assign(holder.style, { width: width + 'px', height: (H - 16) / scale + 'px', transform: `scale(${scale})`, left: Math.max(8, (W - width * scale) / 2) + 'px', top: '8px' });
  overlay();
}
const origin = () => ({ x: holder.offsetLeft, y: holder.offsetTop });
function rect(el) { const r = el.getBoundingClientRect(), o = origin(); return { x: o.x + r.left * scale, y: o.y + r.top * scale, w: r.width * scale, h: r.height * scale }; }
function inner(e) { const s = stage.getBoundingClientRect(), o = origin(); return { x: (e.clientX - s.left - o.x) / scale, y: (e.clientY - s.top - o.y) / scale }; }
const place = (n, r) => Object.assign(n.style, { display: 'block', left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
function overlay() {
  if (!ready) return;
  const live = sel && sel.isConnected && sel !== doc.body;
  if (hover && hover.isConnected && hover !== sel && !editing && !drag) place($('#hover'), rect(hover)); else $('#hover').style.display = 'none';
  if (live) place($('#sel'), rect(sel)); else $('#sel').style.display = 'none';
  for (const [id, show] of [['#bar', live && !editing && !drag], ['#fmt', !!editing]]) {
    const b = $(id); b.style.display = show ? 'flex' : 'none';
    if (show) { const r = rect(sel); b.style.left = Math.max(4, Math.min(r.x, stage.clientWidth - b.offsetWidth - 4)) + 'px';
      b.style.top = Math.max(4, Math.min(r.y - b.offsetHeight - 6, stage.clientHeight - b.offsetHeight - 4)) + 'px'; }
  }
  if (editing) { const r = rect(editing), W = stage.clientWidth, H = stage.clientHeight;   // Loch im Schild: hier wird getippt
    shield.style.clipPath = `polygon(evenodd,0 0,${W}px 0,${W}px ${H}px,0 ${H}px,0 0,${r.x}px ${r.y}px,${r.x + r.w}px ${r.y}px,${r.x + r.w}px ${r.y + r.h}px,${r.x}px ${r.y + r.h}px,${r.x}px ${r.y}px)`;
  } else shield.style.clipPath = '';
  $('#empty').style.display = doc.body && !doc.body.firstElementChild ? 'block' : 'none';
}
const path = el => { const p = []; while (el && el !== doc.body && el.parentElement) { p.unshift([...el.parentElement.children].indexOf(el)); el = el.parentElement; } return p; };
const at_ = p => p.reduce((e, i) => e?.children[i], doc.body) || null;
function pick(p) {
  let el = doc.elementFromPoint(p.x, p.y);
  if (!el || el === doc.documentElement) return doc.body;
  return el.closest('svg') || el;
}
const name = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : el.classList[0] ? '.' + el.classList[0] : '');

/* ---------- Auswahl und Aktionen ---------- */
function select(el) {
  if (editing && el !== editing) endEdit();
  sel = el || null; if (sel) $('#tag').textContent = name(sel);
  panel(); overlay(); $$('.layer').forEach(l => l.classList.toggle('on', l.el === sel));
}
function startEdit() {
  if (!sel || /^(IMG|HR|VIDEO|INPUT|TEXTAREA|BODY)$/.test(sel.tagName) || sel.closest('svg')) return;
  editing = sel; editing.contentEditable = 'true'; overlay(); frame.focus(); editing.focus();
  const s = frame.contentWindow.getSelection(); s.selectAllChildren(editing);
}
function endEdit() {
  if (!editing) return;
  const e = editing; editing = null; e.removeAttribute('contenteditable'); frame.contentWindow.getSelection().removeAllRanges(); window.focus(); overlay(); changed();
}
const free = el => /absolute|fixed/.test(frame.contentWindow.getComputedStyle(el).position);
const act = {
  del() { if (!sel || sel === doc.body) return; const n = sel.nextElementSibling || sel.previousElementSibling || sel.parentElement; sel.remove(); select(n === doc.body ? null : n); changed(); },
  dup() { if (!sel || sel === doc.body) return; const c = sel.cloneNode(true); c.removeAttribute('id'); sel.after(c);
    if (free(c)) { c.style.left = c.offsetLeft + 20 + 'px'; c.style.top = c.offsetTop + 20 + 'px'; } select(c); changed(); },
  up() { move(-1); }, down() { move(1); },
  parent() { if (sel?.parentElement && sel.parentElement !== doc.body) select(sel.parentElement); },
  edit: startEdit,
  copy() { if (sel && sel !== doc.body) clip = sel.outerHTML; },
  paste() { if (clip) add(clip, sel && sel !== doc.body ? { ref: sel, where: 'after' } : { ref: doc.body, where: 'inside' }); },
};
function move(d) {
  if (!sel || sel === doc.body) return;
  if (free(sel)) { sel.style.zIndex = (parseInt(sel.style.zIndex) || 1) - d; }
  else { const o = d < 0 ? sel.previousElementSibling : sel.nextElementSibling; if (!o) return; d < 0 ? o.before(sel) : o.after(sel); }
  overlay(); changed();
}
function ensureCss() {
  if (doc.getElementById('wf-css')) return;
  const s = doc.createElement('style'); s.id = 'wf-css'; s.textContent = WFCSS; doc.head.insertBefore(s, doc.head.querySelector('style:not([data-webify]), link[rel=stylesheet]'));   // vorne: eigene Regeln gewinnen
}
function fragment(html) {
  const t = doc.createElement('template'); t.innerHTML = html;
  return t.content.firstElementChild;
}
function add(html, target) {
  if (/class="wf-/.test(html)) ensureCss();
  const n = doc.importNode(fragment(html), true), { ref, where } = target;
  where === 'before' ? ref.before(n) : where === 'after' ? ref.after(n) : ref.append(n);
  select(n); n.scrollIntoView({ block: 'nearest' }); changed(); return n;
}

/* ---------- Wohin faellt es? ---------- */
const BOX = /^(BODY|MAIN|SECTION|HEADER|FOOTER|ARTICLE|ASIDE|DIV|NAV|FORM|LI|TD|DETAILS|BLOCKQUOTE|FIGURE)$/;
const top_ = el => { while (el.parentElement && el.parentElement !== doc.body && el.parentElement.tagName !== 'MAIN') el = el.parentElement; return el; };
function target(p, section, moving) {
  let el = pick(p);
  if (moving && moving.contains(el)) return null;
  if (el === doc.body) {
    const kids = [...doc.body.children].filter(c => c !== moving && !/SCRIPT|STYLE/.test(c.tagName) && c.getBoundingClientRect().height);
    const next = kids.find(c => { const r = c.getBoundingClientRect(); return p.y < r.top + r.height / 2; });
    return next ? { ref: next, where: 'before' } : kids.length ? { ref: kids.at(-1), where: 'after' } : { ref: doc.body, where: 'inside' };
  }
  if (section) { el = top_(el); if (moving && (el === moving || el.contains(moving))) return null; }
  while (el.parentElement !== doc.body && frame.contentWindow.getComputedStyle(el).display === 'inline' && !/^(IMG|VIDEO)$/.test(el.tagName)) el = el.parentElement;
  const r = el.getBoundingClientRect(), ps = frame.contentWindow.getComputedStyle(el.parentElement);
  const row = !section && ((ps.display.includes('flex') && !ps.flexDirection.startsWith('column')) || (ps.display.includes('grid') && r.width < el.parentElement.clientWidth * .8));
  const edge = Math.min(16, r.height / 4);
  if (!section && BOX.test(el.tagName) && p.y > r.top + edge && p.y < r.bottom - edge && p.x > r.left + 6 && p.x < r.right - 6) return { ref: el, where: 'inside' };
  return { ref: el, where: (row ? p.x < r.left + r.width / 2 : p.y < r.top + r.height / 2) ? 'before' : 'after', row };
}
function mark(t) {
  const m = $('#drop');
  if (!t) return m.style.display = 'none';
  const r = rect(t.ref), end = t.where === 'after';
  m.className = t.where === 'inside' ? 'inside' : '';
  place(m, t.where === 'inside' ? r : t.row ? { x: r.x + (end ? r.w : 0) - 2, y: r.y, w: 5, h: r.h } : { x: r.x, y: r.y + (end ? r.h : 0) - 2, w: r.w, h: 5 });
}
const overStage = e => { const s = stage.getBoundingClientRect(); return e.clientX > s.left && e.clientX < s.right && e.clientY > s.top && e.clientY < s.bottom; };

/* ---------- Ziehen (Bibliothek, Elemente, Griffe, Malen) ---------- */
function begin(e, d) {
  drag = { sx: e.clientX, sy: e.clientY, moved: false, ...d };
  e.preventDefault(); e.target.setPointerCapture?.(e.pointerId);
}
window.addEventListener('pointermove', e => {
  if (!drag) { if (e.target === shield && ready && mode === 'select') { hover = pick(inner(e)); if (hover === doc.body) hover = null; overlay(); } return; }
  const dx = (e.clientX - drag.sx) / scale, dy = (e.clientY - drag.sy) / scale;
  if (!drag.moved && Math.hypot(dx, dy) * scale < 5) return;
  drag.moved = true;
  if (drag.kind === 'new' || drag.kind === 'order') {
    Object.assign($('#ghost').style, { display: 'block', left: e.clientX + 12 + 'px', top: e.clientY + 8 + 'px' });
    $('#ghost').textContent = drag.label;
    const p = inner(e), h = frame.contentWindow.innerHeight;
    if (p.y < 40) frame.contentWindow.scrollBy(0, -20); else if (p.y > h - 40) frame.contentWindow.scrollBy(0, 20);
    drag.to = overStage(e) ? target(p, drag.section, drag.el) : null; mark(drag.to); overlay();
  } else if (drag.kind === 'free') { drag.el.style.left = Math.round(drag.l + dx) + 'px'; drag.el.style.top = Math.round(drag.t + dy) + 'px'; overlay(); }
  else if (drag.kind === 'resize') {
    if (drag.dir.includes('e')) drag.el.style.width = Math.max(10, Math.round(drag.w + dx)) + 'px';
    if (drag.dir.includes('s')) drag.el.style.height = Math.max(4, Math.round(drag.h + dy)) + 'px';
    overlay();
  } else if (drag.kind === 'draw') preview(e);
});
window.addEventListener('pointerup', e => {
  const d = drag; drag = null; if (!d) return;
  $('#ghost').style.display = 'none'; mark(null);
  if (d.kind === 'draw') return paintEnd(e, d);
  if (d.kind === 'new') {
    if (d.moved) { if (d.to) add(d.html, d.to); }
    else if (ready) {    // Klick statt Ziehen: hinter die Auswahl bzw. ans Seitenende
      const host = doc.querySelector('main') || doc.body;
      const after = sel && sel !== doc.body ? (d.section ? top_(sel) : sel) : null;
      add(d.html, after ? { ref: after, where: 'after' } : { ref: host, where: 'inside' });
    }
  } else if (d.kind === 'order' && d.moved && d.to && d.to.ref !== d.el && !d.el.contains(d.to.ref)) {
    d.to.where === 'before' ? d.to.ref.before(d.el) : d.to.where === 'after' ? d.to.ref.after(d.el) : d.to.ref.append(d.el);
    select(d.el); changed();
  } else if ((d.kind === 'free' || d.kind === 'resize') && d.moved) { panel(); changed(); }
  if (d.hit && !d.moved && d.hit !== sel) select(d.hit);       // Klick ohne Ziehen: das angeklickte Kind waehlen
  overlay();
});
function startMove(e) {
  if (!sel || sel === doc.body) return;
  if ($('#free').checked || free(sel)) {
    const cs = frame.contentWindow.getComputedStyle(sel);
    if (cs.position === 'static') sel.style.position = 'relative';
    const abs = free(sel);
    begin(e, { kind: 'free', el: sel, l: abs ? sel.offsetLeft - parseFloat(cs.marginLeft) : parseFloat(cs.left) || 0, t: abs ? sel.offsetTop - parseFloat(cs.marginTop) : parseFloat(cs.top) || 0 });
  } else begin(e, { kind: 'order', el: sel, label: name(sel), section: sel.parentElement === doc.body || sel.parentElement.tagName === 'MAIN' });
}
shield.addEventListener('pointerdown', e => {
  if (!ready || e.button) return;
  if (editing) return endEdit();
  if (mode !== 'select') return begin(e, { kind: 'draw', p: inner(e), pts: [inner(e)] });
  const hit = pick(inner(e));
  if (!(sel && sel !== doc.body && sel.contains(hit))) select(hit);
  if (sel !== doc.body) { startMove(e); drag.hit = hit; }
});
shield.addEventListener('dblclick', e => { if (mode !== 'select') return; select(pick(inner(e))); if (sel.tagName === 'IMG') send('image'); else startEdit(); });
stage.addEventListener('wheel', e => { e.preventDefault(); frame.contentWindow.scrollBy({ left: e.deltaX / scale, top: e.deltaY / scale, behavior: 'instant' }); overlay(); }, { passive: false });
$$('#sel i').forEach(h => h.addEventListener('pointerdown', e => { e.stopPropagation(); begin(e, { kind: 'resize', el: sel, dir: h.dataset.r, w: sel.offsetWidth, h: sel.offsetHeight }); }));
$('#bar').addEventListener('pointerdown', e => { if (e.target.dataset.a === 'grab') startMove(e); });
$('#bar').addEventListener('click', e => { const a = e.target.closest('button')?.dataset.a; if (act[a]) act[a](); });
$('#fmt').addEventListener('mousedown', e => { if (e.target.tagName !== 'INPUT') e.preventDefault(); });
$('#fmt').addEventListener('click', e => {
  const c = e.target.closest('button')?.dataset.c; if (!c) return;
  if (c === 'done') return endEdit();
  if (c === 'createLink') return send('link');
  doc.execCommand(c); overlay();
});
$('#fmt input').addEventListener('input', e => { doc.execCommand('foreColor', false, e.target.value); });

/* Bilddateien aus dem Dateimanager direkt auf die Seite ziehen */
stage.addEventListener('dragover', e => { e.preventDefault(); if (ready) mark(target(inner(e), false)); });
stage.addEventListener('dragleave', () => mark(null));
stage.addEventListener('drop', e => {
  e.preventDefault(); mark(null);
  const f = [...e.dataTransfer.files].find(f => f.type.startsWith('image/')); if (!f || !ready) return;
  const t = target(inner(e), false), r = new FileReader();
  r.onload = () => { pending = t; send('drop', { name: f.name, data: r.result }); };
  r.readAsDataURL(f);
});
function placeImage(src) {
  if (pending) { const t = pending; pending = null;
    if (t.ref.tagName === 'IMG') { t.ref.src = src; select(t.ref); return changed(); }
    const n = add(`<img class="wf-img" src="${PH()}" alt="">`, t); n.src = src; return changed(); }
  if (sel?.tagName === 'IMG') { sel.src = src; sel.removeAttribute('srcset'); }
  else if (sel) { sel.style.backgroundImage = `url("${src}")`; sel.style.backgroundSize = 'cover'; sel.style.backgroundPosition = 'center'; }
  panel(); changed();
}
function makeLink(url) { if (editing && url) { frame.focus(); doc.execCommand('createLink', false, url); overlay(); } }

/* ---------- Malen ---------- */
const canvas = $('#draw'), ctx = canvas.getContext('2d');
function preview(e) {
  canvas.width = stage.clientWidth; canvas.height = stage.clientHeight;
  const o = origin(), p = inner(e), a = drag.p, X = v => o.x + v * scale, Y = v => o.y + v * scale;
  ctx.strokeStyle = ctx.fillStyle = $('#paint').value; ctx.lineWidth = 3; ctx.lineCap = 'round';
  ctx.beginPath();
  if (mode === 'pen') { drag.pts.push(p); drag.pts.forEach((q, i) => i ? ctx.lineTo(X(q.x), Y(q.y)) : ctx.moveTo(X(q.x), Y(q.y))); }
  else if (mode === 'line') { ctx.moveTo(X(a.x), Y(a.y)); ctx.lineTo(X(p.x), Y(p.y)); }
  else if (mode === 'ellipse') ctx.ellipse(X((a.x + p.x) / 2), Y((a.y + p.y) / 2), Math.abs(p.x - a.x) * scale / 2, Math.abs(p.y - a.y) * scale / 2, 0, 0, 7);
  else ctx.rect(X(a.x), Y(a.y), (p.x - a.x) * scale, (p.y - a.y) * scale);
  ctx.stroke();
}
function paintEnd(e, d) {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const a = d.p, p = inner(e), col = $('#paint').value;
  const pts = mode === 'pen' ? [...d.pts, p] : [a, p];
  let x = Math.min(...pts.map(q => q.x)), y = Math.min(...pts.map(q => q.y));
  let w = Math.max(...pts.map(q => q.x)) - x, h = Math.max(...pts.map(q => q.y)) - y;
  if (mode !== 'text' && Math.max(w, h) < 6) return;
  // Gehoert zum Abschnitt unter dem Startpunkt und wandert mit ihm mit
  let host = pick(a); host = host === doc.body ? doc.body : top_(host);
  while (/^(IMG|SVG|VIDEO|HR|TABLE|UL|OL|P|H\d|A|BUTTON|INPUT)$/i.test(host.tagName)) host = host.parentElement;
  if (frame.contentWindow.getComputedStyle(host).position === 'static') host.style.position = 'relative';
  const r = host.getBoundingClientRect();
  const left = host === doc.body ? x + frame.contentWindow.scrollX : x - r.left - host.clientLeft;
  const topPx = host === doc.body ? y + frame.contentWindow.scrollY : y - r.top - host.clientTop;
  const where = `position: absolute; left: ${(left / host.clientWidth * 100).toFixed(2)}%; top: ${Math.round(topPx)}px; margin: 0; z-index: 2`;
  let html;
  if (mode === 'text') html = `<div style="${where}; font-size: 24px; color: ${col}">Text</div>`;
  else if (mode === 'rect' || mode === 'ellipse') html = `<div style="${where}; width: ${Math.round(w)}px; height: ${Math.round(h)}px; background: ${col}; border-radius: ${mode === 'ellipse' ? '50%' : '8px'}"></div>`;
  else {
    const m = 6; w = Math.round(w + 2 * m); h = Math.round(h + 2 * m);
    const dpath = pts.map((q, i) => (i ? 'L' : 'M') + Math.round(q.x - x + m) + ' ' + Math.round(q.y - y + m)).join(' ');
    html = `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" style="${where.replace(/top: \d+px/, `top: ${Math.round(topPx - m)}px`)}; width: ${w}px; height: ${h}px; overflow: visible"><path d="${dpath}" fill="none" stroke="${col}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }
  const drawn = mode;
  const n = add(html, { ref: host, where: 'inside' });
  if (drawn === 'text') { setMode('select'); select(n); startEdit(); }
}
function setMode(m) {
  endEdit(); mode = m; $$('[data-mode]').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
  shield.style.cursor = m === 'select' ? 'default' : 'crosshair'; if (m !== 'select') { hover = null; overlay(); }
}
$$('[data-mode]').forEach(b => b.onclick = () => setMode(b.dataset.mode));

/* ---------- Linke Leiste ---------- */
let tab = 'ELEMENTS';
function list() {
  const box = $('#list'); box.textContent = '';
  if (tab === 'LAYERS') {
    if (!ready) return;
    const walk = (el, depth) => { for (const c of el.children) {
      if (/SCRIPT|STYLE/.test(c.tagName) || depth > 6) continue;
      const d = document.createElement('div'); d.className = 'layer' + (c === sel ? ' on' : ''); d.el = c; d.style.paddingLeft = 6 + depth * 10 + 'px';
      d.textContent = name(c) + ' ' + (c.children.length ? '' : c.textContent.trim().slice(0, 24));
      d.onclick = () => { c.scrollIntoView({ block: 'center' }); select(c); }; box.append(d);
      if (c.tagName.toLowerCase() !== 'svg') walk(c, depth + 1);
    } };
    return walk(doc.body, 0);
  }
  for (const [label, ico, html] of { ELEMENTS, SECTIONS, TEMPLATES }[tab]) {
    const d = document.createElement('div'); d.className = 'tile'; d.innerHTML = `<b>${ico}</b>${label}`;
    if (tab === 'TEMPLATES') d.onclick = () => send('template', { html: html() });
    else d.onpointerdown = e => { endEdit(); setMode('select'); begin(e, { kind: 'new', html, label, section: tab === 'SECTIONS' }); drag.sx = e.clientX; };
    box.append(d);
  }
}
$$('[data-tab]').forEach(b => b.onclick = () => { tab = b.dataset.tab; $$('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); list(); });
function useTemplate(html) { push(html); sent = html; send('change', { html }); load(html, base_); }

/* ---------- Rechte Leiste ---------- */
const hex = c => { const x = document.createElement('canvas').getContext('2d'); x.fillStyle = '#000000'; x.fillStyle = c; const v = x.fillStyle;
  return v[0] === '#' ? v : '#' + v.match(/\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, '0')).join(''); };
function setStyle(prop, value) {
  if (!sel) return;
  const all = $('#all')?.checked && sel !== doc.body;
  if (!all) value === '' ? sel.style.removeProperty(prop) : sel.style.setProperty(prop, value);
  else {
    let s = doc.getElementById('wf-styles'); if (!s) { s = doc.createElement('style'); s.id = 'wf-styles'; doc.head.append(s); }
    const q = sel.classList[0] ? '.' + CSS.escape(sel.classList[0]) : sel.tagName.toLowerCase();
    let rule = [...s.sheet.cssRules].find(r => r.selectorText === q);
    if (!rule) rule = s.sheet.cssRules[s.sheet.insertRule(q + ' {}', s.sheet.cssRules.length)];
    sel.style.removeProperty(prop); rule.style.setProperty(prop, value, 'important');
    s.textContent = '\n' + [...s.sheet.cssRules].map(r => r.cssText).join('\n') + '\n';
  }
  overlay(); changedSoon();
}
/* Farbvariablen der Seite (:root), z.B. --lime: einmal aendern, ueberall neu */
function variables() {
  const out = {};
  for (const sheet of doc.styleSheets) { let rules; try { rules = sheet.cssRules; } catch { continue; }
    if (sheet.ownerNode.media === 'not all') continue;
    for (const r of rules) if (r.selectorText === ':root' || r.selectorText === 'html') for (const p of r.style) if (p.startsWith('--')) out[p] = r.style.getPropertyValue(p).trim(); }
  return Object.entries(out).filter(([, v]) => CSS.supports('color', v));
}
function setVar(p, v) {
  let s = doc.getElementById('wf-theme'); if (!s) { s = doc.createElement('style'); s.id = 'wf-theme'; s.textContent = ':root {}'; doc.head.append(s); }
  doc.head.append(s);
  const vars = Object.fromEntries([...s.textContent.matchAll(/(--[\w-]+):\s*([^;}]+)/g)].map(m => [m[1], m[2].trim()]));
  vars[p] = v; s.textContent = ':root { ' + Object.entries(vars).map(([k, x]) => `${k}: ${x};`).join(' ') + ' }'; overlay(); changedSoon();
}
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
function panel() {
  const P = $('#right'); P.textContent = '';
  if (!ready) return;
  const t = sel || doc.body, cs = frame.contentWindow.getComputedStyle(t);
  if (!sel) sel = doc.body;
  const h = s => P.append(el('h4', {}, s));
  const row = (label, ...w) => P.append(el('div', { className: 'f' }, el('span', {}, label), ...w));
  const color = (label, prop) => { const i = el('input', { type: 'color', value: hex(cs.getPropertyValue(prop)) }); i.oninput = () => setStyle(prop, i.value); row(label, i); };
  const choice = (label, opts, fn) => { const s = el('select', {}, el('option', { value: '-' }, '—'), ...opts.map(([n, v]) => el('option', { value: v }, n))); s.onchange = () => { if (s.value !== '-') fn(s.value); }; row(label, s); };
  const slide = (label, prop, min, max, unit, val, fmt = v => v + unit) => { const i = el('input', { type: 'range', min, max, value: parseFloat(val) || 0 }); i.oninput = () => setStyle(prop, fmt(i.value)); row(label, i); };
  const text = (label, value, fn) => { const i = el('input', { type: 'text', value }); i.onchange = () => { fn(i.value); overlay(); changed(); }; row(label, i); };
  const body = t === doc.body;
  h(body ? 'Ganze Seite' : name(t));
  if (body) {
    text('Seitentitel', doc.title, v => { doc.title = v; });
    const vars = variables();
    if (vars.length) { h('Farben der Seite');
      for (const [p, v] of vars) { const i = el('input', { type: 'color', value: hex(v) }); i.oninput = () => setVar(p, i.value); row(p.slice(2), i); } }
  } else {
    P.append(el('label', {}, el('input', { type: 'checkbox', id: 'all' }), ' Auf alle gleichen anwenden'));
    if (t.tagName === 'IMG' || t.tagName === 'VIDEO') {
      h('Datei');
      if (t.tagName === 'IMG') { const b = el('button', {}, '🖼 Bild wählen …'); b.onclick = () => send('image'); P.append(b); text('Beschreibung', t.alt, v => { t.alt = v; }); }
      const src = t.getAttribute('src') || ''; text('Adresse', src.startsWith('data:') ? '' : src, v => { if (v) t.setAttribute('src', v); });
    }
    const a = t.closest('a');
    if (a) { h('Link'); text('Ziel', a.getAttribute('href') || '', v => a.setAttribute('href', v)); }
    const c = t.closest('.wf-count');
    if (c) { h('Countdown'); text('Ziel', c.dataset.ziel, v => { c.dataset.ziel = v; }); }
  }
  h('Farben');
  color('Schrift', 'color'); color('Hintergrund', 'background-color');
  const sw = el('div', { className: 'swatches' });
  for (const g of ['none', 'linear-gradient(135deg,#e83e8c,#7b4dff)', 'linear-gradient(135deg,#f97316,#be123c)', 'linear-gradient(135deg,#06b6d4,#1d4ed8)', 'linear-gradient(135deg,#a3e635,#0d9488)', 'linear-gradient(180deg,#111827,#374151)', 'radial-gradient(circle at top,#fde68a,#f9a8d4)']) {
    const b = el('button', { title: 'Verlauf' }, g === 'none' ? '∅' : ''); b.style.background = g === 'none' ? '' : g; b.onclick = () => setStyle('background-image', g); sw.append(b); }
  P.append(sw);
  const bg = el('button', {}, 'Hintergrundbild …'); bg.onclick = () => send('image'); if (t.tagName !== 'IMG') P.append(el('div', { className: 'f' }, bg));
  h('Schrift');
  choice('Art', [['System', 'system-ui, sans-serif'], ['Ubuntu', 'Ubuntu, sans-serif'], ['Serifen', 'Georgia, serif'], ['Schreibmaschine', 'monospace'], ['Handschrift', 'cursive'], ['Plakat', 'Impact, fantasy']], v => setStyle('font-family', v));
  slide('Größe', 'font-size', 8, 120, 'px', cs.fontSize);
  choice('Stärke', [['Dünn', '300'], ['Normal', '400'], ['Fett', '700'], ['Extrafett', '900']], v => setStyle('font-weight', v));
  choice('Ausrichtung', [['Links', 'left'], ['Mitte', 'center'], ['Rechts', 'right'], ['Blocksatz', 'justify']], v => setStyle('text-align', v));
  h('Größe und Abstand');
  text('Breite', t.style.width, v => setStyle('width', v)); text('Höhe', t.style.height, v => setStyle('height', v));
  slide('Innen', 'padding', 0, 120, 'px', cs.paddingTop);
  if (!body) slide('Außen', 'margin', 0, 100, 'px', cs.marginTop);
  h('Effekte');
  slide('Ecken', 'border-radius', 0, 80, 'px', cs.borderTopLeftRadius);
  choice('Schatten', [['Keiner', 'none'], ['Leicht', '0 4px 12px rgba(0,0,0,.15)'], ['Stark', '0 20px 50px rgba(0,0,0,.35)'], ['Leuchten', '0 0 30px rgba(232,62,140,.7)'], ['Comic', '8px 8px 0 #1d1826']], v => setStyle('box-shadow', v));
  if (!body) {
    slide('Drehen', 'rotate', -180, 180, 'deg', cs.rotate);
    slide('Deckkraft', 'opacity', 5, 100, '', cs.opacity * 100, v => String(v / 100));
    choice('Animation', [['Keine', 'none'], ['Einblenden', 'wf-fade 1s both'], ['Hochkommen', 'wf-rise .8s both'], ['Aufploppen', 'wf-pop .6s both'], ['Pulsieren', 'wf-pulse 1.6s infinite'], ['Schweben', 'wf-float 3s ease-in-out infinite']], v => { ensureCss(); setStyle('animation', v); });
  }
  if (sel === doc.body) $('#sel').style.display = 'none';
}

/* ---------- Tasten und Knoepfe ---------- */
window.addEventListener('keydown', e => {
  if (e.key === 'Escape') { endEdit(); setMode('select'); return select(null); }
  if (editing || (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName) && e.target.type !== 'range')) return;
  const k = e.key.toLowerCase();
  if (e.ctrlKey) {
    const f = { z: () => step(e.shiftKey ? 1 : -1), y: () => step(1), c: act.copy, v: act.paste, x: () => { act.copy(); act.del(); }, d: act.dup }[k];
    if (f) { e.preventDefault(); f(); }
    return;
  }
  if (k === 'delete' || k === 'backspace') { e.preventDefault(); return act.del(); }
  const m = { v: 'select', t: 'text', r: 'rect', o: 'ellipse', l: 'line', p: 'pen' }[k]; if (m) return setMode(m);
  const a = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] }[k];
  if (a && sel && sel !== doc.body) {
    e.preventDefault(); const n = e.shiftKey ? 10 : 1, cs = frame.contentWindow.getComputedStyle(sel);
    if (cs.position === 'static') sel.style.position = 'relative';
    const abs = free(sel);
    const l = abs ? sel.offsetLeft - parseFloat(cs.marginLeft) : parseFloat(cs.left) || 0, t = abs ? sel.offsetTop - parseFloat(cs.marginTop) : parseFloat(cs.top) || 0;
    sel.style.left = l + a[0] * n + 'px'; sel.style.top = t + a[1] * n + 'px'; overlay(); changedSoon();
  }
});
$$('[data-width]').forEach(b => b.onclick = () => { width = +b.dataset.width; $$('[data-width]').forEach(x => x.classList.toggle('on', x === b)); layout(); setTimeout(overlay, 100); });
$('#zoom').onchange = layout; $('#undo').onclick = () => step(-1); $('#redo').onclick = () => step(1);
new ResizeObserver(layout).observe(stage);
setInterval(() => { if (!drag) overlay(); }, 250);      // Bilder laden nach, Animationen bewegen sich

window.WF = {
  load(html, base, live, reset) { base_ = base; load(html, base, live, reset); },
  get, useTemplate, placeImage, makeLink, undo: () => step(-1),
  escape() { endEdit(); setMode('select'); select(null); },
};
list(); send('ready');
