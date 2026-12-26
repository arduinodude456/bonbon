#!/usr/bin/env python3
"""Webify - Website-Baukasten und Editor fuer HTML und CSS"""
import os, sys, re, json, shutil, subprocess, base64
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
UI = os.path.join(BASE, "shell", "webify_ui")

win = window("Webify", 1240, 760)
path = None; html = NEW; saved = NEW; css_key = ""; css = {}; css_saved = {}; ready = False; fresh = True

def js(code, cb=None):
    def done(v, res):
        try: val = v.run_javascript_finish(res).get_js_value().to_string()
        except GLib.Error as e: print(e.message, file=sys.stderr); return
        if cb: cb(val)
    view.run_javascript(code, None, done)
def folder(): return os.path.dirname(path) if path else None

# ---- Stylesheets ----
STYLE = re.compile(r"""(<style(?![^>]*\bid=["']wf-)[^>]*>)""" r"(.*?)(</style>)", re.S | re.I)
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
    return css[css_key]
def set_css(text):
    global html
    if css_key: css[css_key] = text; return
    if text == get_css(): return
    if STYLE.search(html): html = STYLE.sub(lambda m: m[1] + "\n" + text + "\n" + m[3], html, count=1)
    else: html = re.sub(r"(</head>|<body)", lambda m: "<style>\n" + text + "\n</style>\n" + m[1], html, count=1, flags=re.I)

# ---- Ansichten abgleichen ----
def base_url(): return "file://" + GLib.uri_escape_string(folder(), "/", False) + "/" if path else None
def load_visual():
    global fresh
    if not ready: return
    live = {href: css[p] for href, p in linked() if p in css and css[p] != css_saved[p]}
    js("WF.load(%s, %s, %s, %s); ''" % tuple(json.dumps(x) for x in (html, base_url(), live, fresh)))
    fresh = False
def sync(then=lambda: None):
    """Aenderungen der sichtbaren Ansicht in die Quelle uebernehmen"""
    name = stack.get_visible_child_name()
    if name == "html": set_html(text_of(hbuf)); then()
    elif name == "css": set_css(text_of(cbuf)); then()
    elif not ready: then()
    else:
        def got(h):
            set_html(h); then()
        js("WF.get()", got)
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
    if old == "html": set_html(text_of(hbuf)); show(new)
    elif old == "css": set_css(text_of(cbuf)); show(new)
    elif not ready: show(new)
    else:
        def got(h):
            set_html(h); show(new)
        js("WF.get()", got)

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
    global path, html, saved, css_key, fresh
    path = p; html = saved = text; css_key = ""; css.clear(); css_saved.clear(); fresh = True; title()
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

# ---- Bearbeiten (Nachrichten aus dem Baukasten) ----
def images_dir():
    d = os.path.join(folder(), "bilder"); os.makedirs(d, exist_ok=True); return d
def free_name(name):
    base, ext = os.path.splitext(name); t = os.path.join(images_dir(), base + ext); i = 2
    while os.path.exists(t): t = os.path.join(images_dir(), "%s-%d%s" % (base, i, ext)); i += 1
    return t
def place(rel): js("WF.placeImage(%s); ''" % json.dumps(rel))
def url(p): return GLib.uri_escape_string(os.path.relpath(p, folder()), "/", False)
def image():
    if not path: return message(win, "Speichere die Seite zuerst, damit das Bild daneben abgelegt werden kann.")
    p = chooser("Bild wählen", Gtk.FileChooserAction.OPEN, pattern=["*.png", "*.jpg", "*.jpeg", "*.gif", "*.svg", "*.webp"])
    if not p: return
    if os.path.relpath(p, folder()).startswith(".."):
        t = free_name(os.path.basename(p)); shutil.copy(p, t); p = t
    place(url(p))
def dropped(name, data):
    if not path: return place(data)          # noch nicht gespeichert: Bild steckt direkt in der Seite
    t = free_name(os.path.basename(name) or "bild.png")
    with open(t, "wb") as f: f.write(base64.b64decode(data.split(",", 1)[1]))
    place(url(t))
def link():
    d = Gtk.Dialog(title="Link", transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
    e = Gtk.Entry(placeholder_text="https://… oder seite2.html", activates_default=True, margin=12, width_chars=34); d.get_content_area().add(e); d.show_all()
    r = d.run(); t = e.get_text().strip(); d.destroy()
    if r == 1 and t: js("WF.makeLink(%s); ''" % json.dumps(t))
def template(code):
    if html == NEW or confirm(win, "Die Seite durch die Vorlage ersetzen? Mit Strg+Z kommst du zurück."):
        js("WF.useTemplate(%s); ''" % json.dumps(code))
def received(_, result):
    global ready
    m = json.loads(result.get_js_value().to_string())
    try:
        if m["t"] == "ready": ready = True; load_visual()
        elif m["t"] == "change": set_html(m["html"])
        elif m["t"] == "image": GLib.idle_add(image)
        elif m["t"] == "drop": dropped(m["name"], m["data"])
        elif m["t"] == "link": GLib.idle_add(link)
        elif m["t"] == "template": GLib.idle_add(template, m["html"])
    except (OSError, ValueError) as e: message(win, str(e))
def undo():
    if current == "visual": js("WF.undo(); ''"); return
    b = hbuf if current == "html" else cbuf
    if b.can_undo(): b.undo()

# ---- Oberflaeche ----
root = Gtk.Box(orientation=1); bar = Gtk.Box(spacing=4, margin=4)
def tool(box, text, ic, cb, tip=None):
    b = button(text, ic, cb, 18); b.set_tooltip_text(tip or text); b.set_focus_on_click(False); box.add(b); return b
tool(bar, "", "document-new", new, "Neue Seite"); tool(bar, "", "document-open", open_, "Öffnen (Strg+O)")
tool(bar, "", "document-save", lambda: save(), "Speichern (Strg+S)"); tool(bar, "", "document-save-as", lambda: save(ask_name=True), "Speichern unter")
tool(bar, "", "edit-undo", undo, "Rückgängig"); tool(bar, "Im Browser", "web-browser", preview, "Speichern und ansehen")
stack = Gtk.Stack(); switch = Gtk.StackSwitcher(stack=stack); bar.pack_end(switch, False, False, 0); root.add(bar)
body = Gtk.Box()
manager = WebKit2.UserContentManager(); manager.register_script_message_handler("wf"); manager.connect("script-message-received::wf", received)
# Skripte laufen nur im Baukasten selbst; die bearbeitete Seite steckt in einem iframe ohne Skriptrechte
settings = WebKit2.Settings(); settings.set_allow_file_access_from_file_urls(True)
view = WebKit2.WebView.new_with_user_content_manager(manager); view.set_settings(settings)
view.connect("context-menu", lambda *_: True)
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
root.pack_start(body, True, True, 0); status = Gtk.Label(label="Skripte laufen nur in der Vorschau im Browser.", xalign=0, margin=4); root.add(status); win.add(root)
stack.connect("notify::visible-child", switched)
def key(_, e):
    if e.keyval == Gdk.KEY_Escape and current == "visual": js("WF.escape(); ''"); return False
    if not e.state & Gdk.ModifierType.CONTROL_MASK: return False
    k = Gdk.keyval_name(e.keyval).lower()
    f = {"s": lambda: save(), "o": open_, "n": new}.get(k)
    if f: f(); return True
    return False
win.connect("key-press-event", key)
def close(*_):
    guard(Gtk.main_quit); return True
win.connect("delete-event", close)
win.show_all(); title()
if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]): open_path(sys.argv[1])
view.load_uri(GLib.filename_to_uri(os.path.join(UI, "editor.html"))); Gtk.main()
