/* Bausteine, Abschnitte und Seitenvorlagen. Alle Klassen beginnen mit wf-, damit eigene Seiten heil bleiben. */
const PH = (t = 'Bild', w = 800, h = 500) => 'data:image/svg+xml,' + encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><rect width="100%" height="100%" fill="#d9d4e4"/><text x="50%" y="50%" font-family="sans-serif" font-size="${h / 11}" text-anchor="middle" dominant-baseline="middle" fill="#4a4358">${t}</text></svg>`);

const WFCSS = `
:root { --wf-akzent: #e83e8c; --wf-akzent2: #7b4dff; --wf-hell: #f6f3fa; --wf-dunkel: #1d1826; }
.wf-s { padding: 64px max(24px, calc(50% - 520px)); box-sizing: border-box; }
.wf-s *, .wf-s *::before { box-sizing: border-box; }
.wf-s h1 { font-size: clamp(2.4rem, 6vw, 4.6rem); line-height: 1.05; margin: 0 0 18px; }
.wf-s h2 { font-size: clamp(1.8rem, 4vw, 2.8rem); line-height: 1.15; margin: 0 0 16px; }
.wf-center { text-align: center; }
.wf-dark { background: var(--wf-dunkel); color: #fff; }
.wf-light { background: var(--wf-hell); color: var(--wf-dunkel); }
.wf-grad { background: linear-gradient(135deg, var(--wf-akzent), var(--wf-akzent2)); color: #fff; }
.wf-btn { display: inline-block; padding: 13px 26px; margin: 4px; border: 0; border-radius: 99px; background: var(--wf-akzent); color: #fff; font: inherit; font-weight: 700; text-decoration: none; cursor: pointer; transition: transform .2s; }
.wf-btn:hover { transform: translateY(-3px); }
.wf-btn-line { background: transparent; color: inherit; border: 2px solid currentColor; }
.wf-row { display: flex; flex-wrap: wrap; gap: 28px; align-items: center; }
.wf-row > * { flex: 1 1 260px; min-width: 0; }
.wf-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 20px; }
.wf-card { padding: 26px; border-radius: 20px; background: #fff; color: #1d1826; box-shadow: 0 10px 30px rgba(20,10,40,.12); }
.wf-card h3 { margin: 8px 0; }
.wf-ico { font-size: 2.4rem; }
.wf-img { display: block; width: 100%; height: auto; border-radius: 18px; }
.wf-nav { display: flex; flex-wrap: wrap; gap: 22px; align-items: center; justify-content: space-between; padding-top: 16px; padding-bottom: 16px; }
.wf-nav a { color: inherit; text-decoration: none; }
.wf-device { max-width: 340px; margin: auto; padding: 14px; border-radius: 34px; background: #222; transform: rotate(3deg); box-shadow: 0 30px 60px rgba(0,0,0,.35); }
.wf-big { display: block; font-size: 2.8rem; font-weight: 800; color: var(--wf-akzent); }
.wf-badge { display: inline-block; padding: 6px 14px; border-radius: 99px; background: var(--wf-akzent); color: #fff; font-size: .85rem; font-weight: 700; }
.wf-quote { margin: 20px 0; padding: 8px 22px; border-left: 6px solid var(--wf-akzent); font-size: 1.3rem; font-style: italic; }
.wf-faq details { margin: 10px 0; padding: 16px 20px; border-radius: 14px; background: #fff; color: #1d1826; }
.wf-faq summary { font-weight: 700; cursor: pointer; }
.wf-line { border-left: 4px solid var(--wf-akzent); padding-left: 24px; }
.wf-mosaic { display: grid; grid-template-columns: repeat(4, 1fr); grid-auto-rows: 180px; gap: 14px; }
.wf-mosaic img { width: 100%; height: 100%; object-fit: cover; border-radius: 16px; }
.wf-mosaic img:first-child { grid-column: span 2; grid-row: span 2; }
.wf-count { display: flex; justify-content: center; gap: 14px; flex-wrap: wrap; }
.wf-count span { min-width: 100px; padding: 16px; border-radius: 16px; background: rgba(255,255,255,.14); }
.wf-count b { display: block; font-size: 2.4rem; }
.wf-form input, .wf-form textarea { display: block; width: 100%; margin: 10px 0; padding: 13px; border: 1px solid #ccc; border-radius: 12px; font: inherit; }
@media (max-width: 700px) { .wf-mosaic { grid-template-columns: repeat(2, 1fr); } .wf-s { padding-top: 40px; padding-bottom: 40px; } }
@keyframes wf-fade { from { opacity: 0; } }
@keyframes wf-rise { from { opacity: 0; translate: 0 40px; } }
@keyframes wf-pop { from { scale: .6; opacity: 0; } }
@keyframes wf-pulse { 50% { scale: 1.06; } }
@keyframes wf-float { 50% { translate: 0 -12px; } }
`;

const card = (i, t, p) => `<div class="wf-card"><div class="wf-ico">${i}</div><h3>${t}</h3><p>${p}</p></div>`;

/* [Name, Zeichen, HTML, braucht wf-CSS] */
const ELEMENTS = [
  ['Überschrift', 'H', '<h2>Neue Überschrift</h2>'],
  ['Text', '¶', '<p>Doppelklick zum Schreiben.</p>'],
  ['Knopf', '⬭', '<a class="wf-btn" href="#">Knopf</a>', 1],
  ['Bild', '🖼', `<img class="wf-img" src="${PH()}" alt="">`, 1],
  ['Box', '▢', '<div style="padding: 24px; border-radius: 16px; background: #eee9f5; color: #1d1826"><p>Zieh etwas in die Box.</p></div>'],
  ['2 Spalten', '◫', '<div class="wf-row"><div><p>Links</p></div><div><p>Rechts</p></div></div>', 1],
  ['3 Spalten', '▥', '<div class="wf-row"><div><p>Links</p></div><div><p>Mitte</p></div><div><p>Rechts</p></div></div>', 1],
  ['Karte', '🂠', card('✨', 'Titel', 'Kurze Beschreibung.'), 1],
  ['Abzeichen', '🏷', '<span class="wf-badge">NEU</span>', 1],
  ['Zitat', '❝', '<blockquote class="wf-quote">Ein Satz, der hängen bleibt.</blockquote>', 1],
  ['Liste', '☰', '<ul><li>Erster Punkt</li><li>Zweiter Punkt</li></ul>'],
  ['Tabelle', '▦', '<table style="border-collapse: collapse; width: 100%"><tr><td style="border: 1px solid #999; padding: 8px">A</td><td style="border: 1px solid #999; padding: 8px">B</td></tr><tr><td style="border: 1px solid #999; padding: 8px">C</td><td style="border: 1px solid #999; padding: 8px">D</td></tr></table>'],
  ['Linie', '―', '<hr>'],
  ['Abstand', '↕', '<div style="height: 60px"></div>'],
  ['Video', '▶', '<video class="wf-img" controls src="video.mp4"></video>', 1],
  ['Aufklapper', '▾', '<details><summary>Mehr anzeigen</summary><p>Versteckter Text.</p></details>'],
];

const SECTIONS = [
  ['Menüleiste', '≡', `<nav class="wf-s wf-nav wf-dark"><strong>Mein Projekt</strong><div class="wf-nav" style="padding: 0"><a href="#">Start</a><a href="#">Funktionen</a><a href="#">Kontakt</a></div><a class="wf-btn" href="#">Los geht's</a></nav>`],
  ['Großer Einstieg', '★', `<header class="wf-s wf-grad wf-center"><h1>Große Überschrift.</h1><p>Ein Satz, der erklärt, worum es geht.</p><a class="wf-btn" style="background: #fff; color: #1d1826" href="#">Jetzt starten</a> <a class="wf-btn wf-btn-line" href="#">Mehr erfahren</a></header>`],
  ['Einstieg mit Gerät', '📱', `<header class="wf-s wf-dark"><div class="wf-row"><div><span class="wf-badge">Neu</span><h1>Dein Gerät.<br>Deine Regeln.</h1><p>Beschreibe hier dein Projekt.</p><a class="wf-btn" href="#">Herunterladen</a></div><div><div class="wf-device"><img class="wf-img" src="${PH('Screenshot', 600, 760)}" alt=""></div></div></div></header>`],
  ['3 Funktionen', '⁂', `<section class="wf-s wf-light"><h2 class="wf-center">Das kann es</h2><div class="wf-grid">${card('⚡', 'Schnell', 'Beschreibung.')}${card('🎨', 'Anpassbar', 'Beschreibung.')}${card('🔒', 'Sicher', 'Beschreibung.')}</div></section>`],
  ['Bild + Text', '◧', `<section class="wf-s"><div class="wf-row"><div><img class="wf-img" src="${PH()}" alt=""></div><div><h2>Erzähl etwas dazu</h2><p>Text neben dem Bild. Auf dem Handy rutscht er darunter.</p></div></div></section>`],
  ['Zahlen', '№', `<section class="wf-s wf-center"><div class="wf-grid"><div><span class="wf-big">2×</span>schneller</div><div><span class="wf-big">100</span>Apps</div><div><span class="wf-big">0 €</span>Preis</div></div></section>`],
  ['Galerie-Mosaik', '▚', `<section class="wf-s"><h2>Galerie</h2><div class="wf-mosaic">${[1, 2, 3, 4, 5].map(i => `<img src="${PH('Bild ' + i)}" alt="">`).join('')}</div></section>`],
  ['Zeitstrahl', '⋮', `<section class="wf-s"><h2>Fahrplan</h2><div class="wf-line"><h3>Januar</h3><p>Erste Version.</p><h3>März</h3><p>Neue Funktionen.</p><h3>Sommer</h3><p>Das große Update.</p></div></section>`],
  ['Preise', '€', `<section class="wf-s wf-light wf-center"><h2>Preise</h2><div class="wf-grid">${['Klein|0 €', 'Mittel|5 €', 'Groß|10 €'].map(x => { const [n, p] = x.split('|'); return `<div class="wf-card"><h3>${n}</h3><span class="wf-big">${p}</span><p>Was drin ist.</p><a class="wf-btn" href="#">Wählen</a></div>`; }).join('')}</div></section>`],
  ['Fragen & Antworten', '?', `<section class="wf-s wf-light wf-faq"><h2>Häufige Fragen</h2><details open><summary>Erste Frage?</summary><p>Antwort.</p></details><details><summary>Zweite Frage?</summary><p>Antwort.</p></details></section>`],
  ['Countdown', '⏱', `<section class="wf-s wf-dark wf-center"><h2>Bald geht's los</h2><div class="wf-count" data-ziel="${new Date().getFullYear() + 1}-01-01T00:00"><span><b>0</b>Tage</span><span><b>0</b>Std.</span><span><b>0</b>Min.</span><span><b>0</b>Sek.</span></div><script>document.querySelectorAll('.wf-count').forEach(c=>{const t=()=>{let s=Math.max(0,(new Date(c.dataset.ziel)-new Date())/1000|0);c.querySelectorAll('b').forEach((b,i)=>b.textContent=[s/86400|0,s/3600%24|0,s/60%60|0,s%60][i])};t();clearInterval(c.t);c.t=setInterval(t,1000)})<\/script></section>`],
  ['Kontakt', '✉', `<section class="wf-s"><h2>Schreib mir</h2><form class="wf-form" action="mailto:du@example.org" method="post" enctype="text/plain"><input name="Name" placeholder="Name"><textarea name="Nachricht" rows="4" placeholder="Nachricht"></textarea><button class="wf-btn">Senden</button></form></section>`],
  ['Aufruf', '➜', `<section class="wf-s wf-grad wf-center"><h2>Bereit?</h2><p>Probier es aus.</p><a class="wf-btn" style="background: #fff; color: #1d1826" href="#">Herunterladen</a></section>`],
  ['Fußzeile', '▁', `<footer class="wf-s wf-dark wf-center" style="padding-top: 28px; padding-bottom: 28px">© Mein Projekt · <a href="#" style="color: inherit">Impressum</a></footer>`],
];

const page = (title, names, vars = '') => `<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<style id="wf-css">${WFCSS}</style>
<style>
body { margin: 0; font-family: system-ui, sans-serif; line-height: 1.6; }
${vars}
</style>
</head>
<body>
${names.map(n => SECTIONS.find(s => s[0] === n)[2]).join('\n')}
</body>
</html>
`;
const TEMPLATES = [
  ['Leere Seite', '□', () => page('Meine Seite', [])],
  ['App-Vorstellung', '📱', () => page('Meine App', ['Menüleiste', 'Einstieg mit Gerät', 'Zahlen', '3 Funktionen', 'Fragen & Antworten', 'Aufruf', 'Fußzeile'])],
  ['Portfolio', '🎨', () => page('Portfolio', ['Menüleiste', 'Großer Einstieg', 'Galerie-Mosaik', 'Bild + Text', 'Kontakt', 'Fußzeile'], ':root { --wf-akzent: #0d9488; --wf-akzent2: #1d4ed8; }')],
  ['Event / Release', '⏱', () => page('Bald geht es los', ['Großer Einstieg', 'Countdown', 'Zeitstrahl', 'Kontakt', 'Fußzeile'], ':root { --wf-akzent: #f97316; --wf-akzent2: #be123c; }')],
  ['Produkt mit Preisen', '€', () => page('Produkt', ['Menüleiste', 'Bild + Text', '3 Funktionen', 'Preise', 'Fragen & Antworten', 'Fußzeile'], ':root { --wf-akzent: #4f46e5; --wf-akzent2: #06b6d4; }')],
];
