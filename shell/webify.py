#!/usr/bin/env python3
"""Webify - WYSIWYG-Editor fuer HTML und CSS"""
import os, sys, re, json, shutil, subprocess
from urllib.parse import unquote
from common import *
try:
    gi.require_version("WebKit2", "4.1"); gi.require_version("GtkSource", "4")
    from gi.repository import WebKit2, GtkSource
except (ValueError, ImportError):
    theme(); message(None, "Webify wird noch eingerichtet (braucht Internet). Versuch es in ein paar Minuten noch einmal."); sys.exit(1)

NEW = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Meine Seite</title>
<style>
body { font-family: sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
</style>
</head>
<body>
<h1>Überschrift</h1>
<p>Klick hier und schreib los.</p>
</body>
</html>
"""
# laeuft nur im Editor, landet nie in der Datei
HELP = r"""
document.designMode = 'on';
window.wfSel = null;
document.addEventListener('mousedown', e => { window.wfSel = e.target; }, true);
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('a,button,input[type=submit]')) e.preventDefault(); }, true);
document.addEventListener('keyup', () => { let n = getSelection().anchorNode; if (n) window.wfSel = n.nodeType == 1 ? n : n.parentElement; }, true);
window.wfEl = () => (window.wfSel && window.wfSel.isConnected) ? window.wfSel : document.body;
window.wfHtml = () => {
  const root = document.documentElement.cloneNode(true);
  root.querySelectorAll('[data-webify]').forEach(n => n.remove());
  root.querySelectorAll('link[data-wfoff]').forEach(n => { n.removeAttribute('data-wfoff'); n.removeAttribute('media'); });
  let out = '';
  for (const n of document.childNodes) {
    if (n.nodeType == 10) out += '<!DOCTYPE ' + n.name + '>\n';
    else if (n.nodeType == 8) out += '<!--' + n.data + '-->\n';
    else if (n == document.documentElement) out += root.outerHTML + '\n';
  }
  return out;
};
"""
PROPS = [("color", "Textfarbe", "color"), ("background-color", "Hintergrund", "color"), ("font-family", "Schriftart", ["sans-serif", "serif", "monospace", "cursive", "Arial", "Georgia"]),
    ("font-size", "Schriftgröße", ["12px", "16px", "20px", "24px", "32px", "48px"]), ("text-align", "Ausrichtung", ["left", "center", "right", "justify"]),
    ("width", "Breite", ["auto", "100%", "50%", "300px"]), ("height", "Höhe", ["auto", "200px"]), ("margin", "Außenabstand", ["0", "10px", "20px", "0 auto"]),
    ("padding", "Innenabstand", ["0", "10px", "20px"]), ("border", "Rahmen", ["none", "1px solid black", "3px dashed #e83e8c"]),
    ("border-radius", "Ecken", ["0", "8px", "20px", "50%"]), ("display", "Anzeige", ["block", "inline-block", "flex", "grid", "none"]),
    ("gap", "Lücke", ["0", "10px", "20px"]), ("justify-content", "Flex-Verteilung", ["flex-start", "center", "space-between", "space-around"])]
BLOCKS = [("Überschrift", "<h2>Neue Überschrift</h2>"), ("Absatz", "<p>Neuer Text</p>"), ("Liste", "<ul><li>Eintrag</li></ul>"),
    ("Knopf", "<button>Knopf</button>"), ("Box (div)", "<div><p>Inhalt</p></div>"), ("2 Spalten", '<div style="display: flex; gap: 20px"><div style="flex: 1"><p>Links</p></div><div style="flex: 1"><p>Rechts</p></div></div>'),
    ("Tabelle", '<table border="1"><tr><td>A</td><td>B</td></tr><tr><td>C</td><td>D</td></tr></table>'), ("Trennlinie", "<hr>"), ("Menüleiste", '<nav><a href="#">Start</a> | <a href="#">Über mich</a> | <a href="#">Kontakt</a></nav>')]

win = window("Webify", 1100, 680)
path = None; html = NEW; saved = NEW; css_key = ""; css = {}; css_saved = {}; baseline = ""; history = []; loading = True

# WebKit wirft Skripte beim Laden ohne JavaScript weg: vorher verstecken, beim Speichern zuruecksetzen
kept = []
def protect(t):
    kept.clear()
    def keep(s): kept.append(s); return "<!--wf:%d-->" % (len(kept) - 1)
    t = re.sub(r"(<!--.*?-->)|<script\b.*?</script\s*>", lambda m: m[1] or keep(m[0]), t, flags=re.S | re.I)
    def tag(m):
        x = re.sub(r"""(\s)(on[a-z]+\s*=)""", r"\1data-wfx-\2", m[0], flags=re.I)
        return re.sub(r"""(\s)((?:href|src|action)\s*=\s*["']?\s*javascript:)""", r"\1data-wfx-\2", x, flags=re.I)
    return re.sub(r"""<[a-zA-Z](?:"[^"]*"|'[^']*'|[^'">])*>""", tag, t)
def restore(t):
    t = re.sub(r"<!--wf:(\d+)-->", lambda m: kept[int(m[1])] if int(m[1]) < len(kept) else m[0], t)
    return t.replace(" data-wfx-", " ")
def js(code, cb=None):
    def done(v, res):
        try: val = v.run_javascript_finish(res).get_js_value().to_string()
        except GLib.Error as e: print(e.message, file=sys.stderr); return
        if cb: cb(restore(val))
    view.run_javascript(code, None, done)
def folder(): return os.path.dirname(path) if path else None

# ---- Stylesheets ----
STYLE = re.compile(r"(<style[^>]*>)(.*?)(</style>)", re.S | re.I)
def linked():
    out = []
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        m = re.search(r"""href\s*=\s*["']([^"']+)["']""", tag)
        if m and "stylesheet" in tag.lower() and "://" not in m[1] and path:
            p = os.path.join(folder(), unquote(m[1].split("?")[0]))
            if os.path.isfile(p): out.append((m[1], p))
    return out
def get_css():
    if not css_key: m = STYLE.search(html); return m[2].strip("\n") if m else ""
    if css_key not in css:
        with open(css_key, errors="replace") as f: css[css_key] = css_saved[css_key] = f.read()
        for _, old in history: old.setdefault(css_key, css[css_key])
    return css[css_key]
def set_css(text):
    global html
    if css_key: css[css_key] = text; return
    if text == get_css(): return
    if STYLE.search(html): html = STYLE.sub(lambda m: m[1] + "\n" + text + "\n" + m[3], html, count=1)
    else: html = re.sub(r"(</head>|<body)", lambda m: "<style>\n" + text + "\n</style>\n" + m[1], html, count=1, flags=re.I)

# ---- Ansichten abgleichen ----
def load_visual():
    global loading
    loading = True
    view.load_html(protect(html), "file://" + GLib.uri_escape_string(folder(), "/", False) + "/" if path else None)
def loaded(v, ev):
    if ev != WebKit2.LoadEvent.FINISHED: return
    def ready(h):
        global baseline, loading
        baseline = h; loading = False
    live = {href: css[p] for href, p in linked() if p in css and css[p] != css_saved[p]}
    js(HELP + """for (const [h, t] of Object.entries(%s)) { const l = [...document.querySelectorAll('link')].find(x => x.getAttribute('href') == h);
        if (l) { l.setAttribute('data-wfoff', ''); l.media = 'not all'; const s = document.createElement('style'); s.setAttribute('data-webify', ''); s.textContent = t; l.after(s); } }
        wfHtml()""" % json.dumps(live), ready)
def sync(then=lambda: None):
    """Aenderungen der sichtbaren Ansicht in die Quelle uebernehmen"""
    name = stack.get_visible_child_name()
    if name == "html": set_html(text_of(hbuf)); then()
    elif name == "css": set_css(text_of(cbuf)); then()
    elif loading: then()
    else:
        def got(h):
            global html, baseline
            if h != baseline: html = baseline = h
            then()
        js("wfHtml()", got)
def set_html(t):
    global html
    html = t
def text_of(b): return b.get_text(b.get_start_iter(), b.get_end_iter(), False)
def fill(b, t):
    b.begin_not_undoable_action(); b.set_text(t); b.end_not_undoable_action()
def show(name):
    if name == "html": fill(hbuf, html)
    elif name == "css": fill_files(); fill(cbuf, get_css())
    else: load_visual()
current = "visual"
def switched(*_):
    global current
    new = stack.get_visible_child_name()
    if new is None or new == current: return
    old, current = current, new
    def go(): show(new); side.set_visible(new == "visual"); tools.set_sensitive(new == "visual")
    if old == "html": set_html(text_of(hbuf)); go()
    elif old == "css": set_css(text_of(cbuf)); go()
    elif loading: go()
    else:
        def got(h):
            global html, baseline
            if h != baseline: html = baseline = h
            go()
        js("wfHtml()", got)

# ---- Datei ----
def dirty(): return html != saved or any(css[p] != css_saved[p] for p in css)
def title(): win.set_title("Webify – " + (os.path.basename(path) if path else "Neue Seite"))
def chooser(text, action, name=None, pattern=None):
    d = Gtk.FileChooserDialog(title=text, transient_for=win, action=action)
    d.add_buttons("Abbrechen", 0, "OK", 1); d.set_current_folder(folder() or os.path.expanduser("~/Dokumente"))
    if pattern:
        f = Gtk.FileFilter(); f.set_name("Passende Dateien")
        for p in pattern: f.add_pattern(p)
        d.add_filter(f)
    if name: d.set_current_name(name); d.set_do_overwrite_confirmation(True)
    r = d.get_filename() if d.run() == 1 else None; d.destroy(); return r
def write(p, t):
    if os.path.exists(p) and not os.path.exists(p + ".bak"): shutil.copy2(p, p + ".bak")   # Original sichern
    with open(p + ".tmp", "w") as f: f.write(t)
    os.replace(p + ".tmp", p)
def save(then=lambda: None, ask_name=False):
    def go():
        global path, saved
        p = path
        if ask_name or not p:
            p = chooser("Speichern", Gtk.FileChooserAction.SAVE, os.path.basename(path) if path else "index.html")
            if not p: return
        try:
            write(p, html)
            for c in css:
                if css[c] != css_saved[c]: write(c, css[c]); css_saved[c] = css[c]
        except OSError as e: return message(win, str(e))
        moved = p != path; path = p; saved = html; title(); status.set_text("Gespeichert: " + p)
        if moved and current == "visual": load_visual()
        then()
    sync(go)
def guard(then):
    def go():
        if not dirty(): return then()
        d = Gtk.MessageDialog(transient_for=win, text="Änderungen speichern?")
        d.add_buttons("Verwerfen", 2, "Abbrechen", 0, "Speichern", 1); r = d.run(); d.destroy()
        if r == 2: then()
        elif r == 1: save(then)
    sync(go)
def use(p, text):
    global path, html, saved, css_key
    path = p; html = saved = text; css_key = ""; css.clear(); css_saved.clear(); history.clear(); title()
    show(current)
def open_path(p):
    try:
        with open(p, errors="strict") as f: use(os.path.abspath(p), f.read())
    except (OSError, UnicodeError) as e: message(win, "Kann die Datei nicht öffnen: " + str(e))
def new(): guard(lambda: use(None, NEW))
def open_():
    def go():
        p = chooser("Website öffnen", Gtk.FileChooserAction.OPEN, pattern=["*.html", "*.htm"])
        if p: open_path(p)
    guard(go)
def preview(): save(lambda: subprocess.Popen(["xdg-open", path]))

# ---- Bearbeiten ----
def command(cmd, arg=None):
    view.grab_focus(); js("document.execCommand(%s, false, %s); ''" % (json.dumps(cmd), json.dumps(arg)))
def insert(code):
    js("""(() => { let e = wfEl(); const t = document.createElement('template'); t.innerHTML = %s;
      const n = t.content.firstChild;
      if (e == document.body || e == document.documentElement) document.body.append(n);
      else { while (e.parentElement != document.body && ['LI','TD','TR','TBODY','SPAN','B','I','A','EM','STRONG','U','FONT'].includes(e.tagName)) e = e.parentElement; e.after(n); }
      window.wfSel = n; n.scrollIntoView({block:'nearest'}); return ''; })()""" % json.dumps(code))
def image():
    if not path: return message(win, "Speichere die Seite zuerst, damit das Bild daneben abgelegt werden kann.")
    p = chooser("Bild einfügen", Gtk.FileChooserAction.OPEN, pattern=["*.png", "*.jpg", "*.jpeg", "*.gif", "*.svg", "*.webp"])
    if not p: return
    rel = os.path.relpath(p, folder())
    if rel.startswith(".."):
        d = os.path.join(folder(), "bilder"); os.makedirs(d, exist_ok=True)
        base, ext = os.path.splitext(os.path.basename(p)); t = os.path.join(d, base + ext); i = 2
        while os.path.exists(t): t = os.path.join(d, "%s-%d%s" % (base, i, ext)); i += 1
        shutil.copy(p, t); rel = os.path.relpath(t, folder())
    insert('<img src="%s" alt="" style="max-width: 100%%">' % GLib.uri_escape_string(rel, "/", False))
def link():
    d = Gtk.Dialog(title="Link", transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
    e = Gtk.Entry(placeholder_text="https://… oder seite2.html", activates_default=True, margin=12, width_chars=34); d.get_content_area().add(e); d.show_all()
    r = d.run(); t = e.get_text().strip(); d.destroy()
    if r == 1 and t: command("createLink", t)
def remove(): js("(() => { const e = wfEl(); if (e != document.body && e != document.documentElement) e.remove(); return ''; })()")
def parent(): js("(() => { const e = wfEl(); if (e != document.body) window.wfSel = e.parentElement; return ''; })()")
def selector(tag, classes, ident):
    if ident: return "#" + ident
    return "." + classes.split()[0] if classes.split() else tag
def apply_style(prop, value):
    if not value.strip() or current != "visual": return
    if scope.get_active_id() == "one":
        js("wfEl().style.setProperty(%s, %s); ''" % (json.dumps(prop), json.dumps(value))); return
    def got(info):
        global html
        sel = selector(*json.loads(info))
        def go():
            global html
            text = get_css(); m = re.search(r"(^|\})(\s*%s\s*\{)([^{}]*)\}" % re.escape(sel), text)
            if m:
                parts = [d.strip() for d in m[3].split(";") if d.strip() and d.split(":")[0].strip() != prop] + ["%s: %s" % (prop, value)]
                text = text[:m.start(3)] + " " + "; ".join(parts) + "; " + text[m.end(3):]
            else: text = text.rstrip() + "\n%s { %s: %s; }\n" % (sel, prop, value)
            set_css(text); js("wfEl().style.removeProperty(%s); wfHtml()" % json.dumps(prop), after)
        def after(h):
            # Auswahl merken, Seite mit neuem CSS neu laden
            def reload(index):
                global html
                if not css_key: set_css(text_new)
                load_visual(); GLib.timeout_add(500, lambda: js("window.wfSel = document.querySelectorAll('*')[%s]; ''" % index) and False)
            text_new = get_css()
            if h != baseline: set_html(h)
            js("String([...document.querySelectorAll('*')].indexOf(wfEl()))", reload)
        sync(go)
    js("JSON.stringify([wfEl().tagName.toLowerCase(), wfEl().getAttribute('class') || '', wfEl().id])", got)
def undo():
    global html
    if current != "visual":
        b = hbuf if current == "html" else cbuf
        if b.can_undo(): b.undo()
        return
    def go():
        global html
        while history and history[-1][0] == html and history[-1][1] == css: history.pop()
        if history:
            html, old = history[-1]; css.update(old); load_visual()
    sync(go)
def tick():
    """Alle 0,7 s: Stand fuer Rueckgaengig merken und Auswahl anzeigen"""
    if current != "visual" or loading: return True
    def go():
        if not history or history[-1] != (html, css):
            history.append((html, dict(css))); del history[:-60]
    sync(go)
    js("(() => { const e = wfEl(); return e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].map(c => '.' + c).join(''); })()", lambda s: selected.set_markup("<b>%s</b>" % GLib.markup_escape_text(s)))
    return True

# ---- Oberflaeche ----
root = Gtk.Box(orientation=1); bar = Gtk.Box(spacing=4, margin=4)
def tool(box, text, ic, cb, tip=None):
    b = button(text, ic, cb, 18); b.set_tooltip_text(tip or text); b.set_focus_on_click(False); box.add(b); return b
tool(bar, "", "document-new", new, "Neue Seite"); tool(bar, "", "document-open", open_, "Öffnen (Strg+O)")
tool(bar, "", "document-save", lambda: save(), "Speichern (Strg+S)"); tool(bar, "", "document-save-as", lambda: save(ask_name=True), "Speichern unter")
tool(bar, "", "edit-undo", undo, "Rückgängig"); tool(bar, "Im Browser", "web-browser", preview, "Speichern und ansehen")
stack = Gtk.Stack(); switch = Gtk.StackSwitcher(stack=stack); bar.pack_end(switch, False, False, 0); root.add(bar)
tools = Gtk.Box(spacing=4, margin_start=4, margin_end=4)
for ic, cmd, tip in [("format-text-bold", "bold", "Fett"), ("format-text-italic", "italic", "Kursiv"), ("format-text-underline", "underline", "Unterstrichen"),
        ("format-justify-left", "justifyLeft", "Links"), ("format-justify-center", "justifyCenter", "Mitte"), ("format-justify-right", "justifyRight", "Rechts"), ("view-list", "insertUnorderedList", "Liste")]:
    tool(tools, "", ic, lambda c=cmd: command(c), tip)
fmt = Gtk.ComboBoxText()
for i, t in [("p", "Absatz"), ("h1", "Überschrift 1"), ("h2", "Überschrift 2"), ("h3", "Überschrift 3"), ("pre", "Code")]: fmt.append(i, t)
def format_(c):
    if c.get_active_id(): command("formatBlock", c.get_active_id()); c.set_active(-1)
fmt.connect("changed", format_); tools.add(fmt)
add = Gtk.MenuButton(label="+ Einfügen"); menu = Gtk.Menu()
for t, cb in [(t, lambda c=c: insert(c)) for t, c in BLOCKS] + [("Bild …", image), ("Link …", link)]:
    i = Gtk.MenuItem(label=t); i.connect("activate", lambda _, cb=cb: cb()); menu.add(i)
menu.show_all(); add.set_popup(menu); tools.add(add); root.add(tools)
body = Gtk.Box()
settings = WebKit2.Settings(); settings.set_enable_javascript_markup(False); settings.set_allow_file_access_from_file_urls(True)
view = WebKit2.WebView(); view.set_settings(settings); view.connect("load-changed", loaded)
view.connect("decide-policy", lambda v, d, t: (d.ignore(), True)[1] if t == WebKit2.PolicyDecisionType.NAVIGATION_ACTION and d.get_navigation_action().get_navigation_type() != WebKit2.NavigationType.OTHER else False)
stack.add_titled(view, "visual", "Visuell")
def editor(lang):
    b = GtkSource.Buffer(language=GtkSource.LanguageManager.get_default().get_language(lang), highlight_syntax=True)
    v = GtkSource.View(buffer=b, monospace=True, show_line_numbers=True, auto_indent=True, tab_width=2, insert_spaces_instead_of_tabs=True, wrap_mode=2)
    s = Gtk.ScrolledWindow(); s.add(v); return b, s
hbuf, hsc = editor("html"); stack.add_titled(hsc, "html", "HTML")
cbuf, csc = editor("css"); cbox = Gtk.Box(orientation=1); files = Gtk.ComboBoxText(margin=4); cbox.add(files); cbox.pack_start(csc, True, True, 0); stack.add_titled(cbox, "css", "CSS")
filling = False
def fill_files():
    global filling, css_key
    filling = True; files.remove_all(); files.append("", "<style> in der HTML-Datei")
    for href, p in linked(): files.append(p, href)
    if not files.set_active_id(css_key): css_key = ""; files.set_active_id("")
    filling = False
def pick_file(c):
    global css_key
    if filling or c.get_active_id() is None: return
    set_css(text_of(cbuf)); css_key = c.get_active_id(); fill(cbuf, get_css())
files.connect("changed", pick_file)
body.pack_start(stack, True, True, 0)
side = Gtk.Box(orientation=1, spacing=6, margin=8)
selected = Gtk.Label(label="body", xalign=0, ellipsize=3, max_width_chars=22); side.add(selected)
row = Gtk.Box(spacing=4); tool(row, "Außen", "go-up", parent, "Umgebendes Element wählen"); tool(row, "Löschen", "edit-delete", remove); side.add(row)
scope = Gtk.ComboBoxText(); scope.append("one", "Nur dieses Element"); scope.append("all", "Alle gleichen (CSS)"); scope.set_active_id("one"); side.add(scope)
for prop, label, kind in PROPS:
    r = Gtk.Box(spacing=6); r.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
    if kind == "color":
        w = Gtk.ColorButton(use_alpha=False)
        w.connect("color-set", lambda w, p=prop: apply_style(p, "#%02x%02x%02x" % tuple(round(x * 255) for x in list(w.get_rgba())[:3])))
    else:
        w = Gtk.ComboBoxText.new_with_entry(); w.get_child().set_width_chars(9)
        for v in kind: w.append_text(v)
        w.connect("changed", lambda w, p=prop: w.get_active() >= 0 and apply_style(p, w.get_active_text()))
        w.get_child().connect("activate", lambda e, p=prop: apply_style(p, e.get_text()))
    r.add(w); side.add(r)
sidesc = Gtk.ScrolledWindow(); sidesc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sidesc.add(side); side.show_all(); body.pack_start(sidesc, False, False, 0)
side = sidesc
root.pack_start(body, True, True, 0); status = Gtk.Label(label="Skripte laufen nur in der Vorschau im Browser.", xalign=0, margin=4); root.add(status); win.add(root)
stack.connect("notify::visible-child", switched)
def key(_, e):
    if not e.state & Gdk.ModifierType.CONTROL_MASK: return False
    k = Gdk.keyval_name(e.keyval).lower()
    f = {"s": lambda: save(), "o": open_, "n": new}.get(k) or (undo if k == "z" and current == "visual" else None)
    if f: f(); return True
    return False
win.connect("key-press-event", key)
def close(*_):
    guard(Gtk.main_quit); return True
win.connect("delete-event", close)
win.show_all(); title()
if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]): open_path(sys.argv[1])
else: load_visual()
GLib.timeout_add(700, tick); Gtk.main()
