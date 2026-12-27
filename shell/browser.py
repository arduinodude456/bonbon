#!/usr/bin/env python3
"""Bonbon Web: kleiner Browser auf demselben WebKit wie der Rest von Bonbon"""
import gi, urllib.parse
gi.require_version("WebKit2", "4.1")
from gi.repository import WebKit2
from common import *

START = "https://duckduckgo.com/"

# Lesezeichen und Verlauf: je Zeile "Adresse<TAB>Titel", nur fuer den Besitzer lesbar
DATA = os.path.expanduser("~/.config/bonbon")

def read(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f: return [l.rstrip("\n").split("\t", 1) for l in f if "\t" in l]
    except OSError: return []

def write(name, rows):
    os.makedirs(DATA, exist_ok=True); path = os.path.join(DATA, name)
    with open(os.open(path + ".neu", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.writelines("%s\t%s\n" % (u, t) for u, t in rows)
    os.replace(path + ".neu", path)

def entry(v):
    return [v.get_uri(), " ".join((v.get_title() or v.get_uri()).split())]

def remember(v, event):
    if event == WebKit2.LoadEvent.FINISHED and (v.get_uri() or "").startswith("http"):
        e = entry(v); write("web-verlauf", ([e] + [r for r in read("web-verlauf") if r[0] != e[0]])[:500])

def bookmark():
    v = current()
    if not v or not v.get_uri(): return
    e = entry(v); rows = read("web-lesezeichen"); rest = [r for r in rows if r[0] != e[0]]
    write("web-lesezeichen", rest if len(rest) != len(rows) else rows + [e])
    win.set_title("Lesezeichen entfernt" if len(rest) != len(rows) else "Lesezeichen gespeichert")

def listing(button):
    menu = Gtk.Menu()
    def item(text, action=None):
        i = Gtk.MenuItem(label=text[:60]); menu.append(i)
        if action: i.connect("activate", lambda _: action())
        else: i.set_sensitive(False)
    def open_(u): current().load_uri(u)
    item("Seite merken / vergessen (Strg+D)", bookmark)
    for head, name, n in (("Lesezeichen", "web-lesezeichen", 30), ("Zuletzt besucht", "web-verlauf", 15)):
        menu.append(Gtk.SeparatorMenuItem()); item(head)
        for u, t in read(name)[:n]: item(t, lambda u=u: open_(u))
    menu.append(Gtk.SeparatorMenuItem()); item("Verlauf löschen", lambda: write("web-verlauf", []))
    menu.show_all(); menu.popup_at_widget(button, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None)

def address(t):
    t = t.strip()
    if "://" in t or t.startswith("about:"): return t
    if " " not in t and ("." in t or t.startswith("localhost")): return "https://" + t
    return START + "?q=" + urllib.parse.quote(t)

def download(context, d):
    def destination(d, name):
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or os.path.expanduser("~/Downloads")
        os.makedirs(folder, exist_ok=True)
        stem, ext = os.path.splitext(os.path.basename(name) or "Datei"); path = os.path.join(folder, stem + ext); n = 1
        while os.path.exists(path): n += 1; path = os.path.join(folder, "%s (%d)%s" % (stem, n, ext))
        d.set_destination(GLib.filename_to_uri(path, None)); return True
    d.connect("decide-destination", destination)
    d.connect("finished", lambda d: win.set_title("Download beendet – Bonbon Web"))

def policy(view, decision, kind):
    if kind == WebKit2.PolicyDecisionType.RESPONSE and not decision.is_mime_type_supported():
        decision.download(); return True
    return False

def current(): return book.get_nth_page(book.get_current_page())

def show(*_):
    v = current()
    if not v: return
    if not url.is_focus(): url.set_text(v.get_uri() or "")
    win.set_title(v.get_title() or "Bonbon Web")

def add(uri=None, related=None):
    v = WebKit2.WebView.new_with_related_view(related) if related else WebKit2.WebView()
    label = Gtk.Label(label="Neuer Tab", ellipsize=3, width_chars=14, max_width_chars=14)
    tab = Gtk.Box(spacing=4); x = Gtk.Button(label="×", relief=Gtk.ReliefStyle.NONE); tab.add(label); tab.add(x); tab.show_all()
    x.connect("clicked", lambda _: close(v))
    v.connect("notify::title", lambda *_: (label.set_text(v.get_title() or "Neuer Tab"), show()))
    v.connect("notify::uri", show); v.connect("load-changed", remember); v.connect("decide-policy", policy); v.connect("close", close)
    v.connect("create", lambda v, a: add(related=v))
    v.show(); n = book.append_page(v, tab); book.set_tab_reorderable(v, True); book.set_current_page(n)
    if uri: v.load_uri(uri)
    return v

def close(v):
    book.remove_page(book.page_num(v)); v.destroy()
    if not book.get_n_pages(): Gtk.main_quit()

def key(w, e):
    if not e.state & Gdk.ModifierType.CONTROL_MASK: return False
    k = Gdk.keyval_name(e.keyval).lower()
    if k == "t": add(START); url.grab_focus()
    elif k == "w": close(current())
    elif k == "l": url.grab_focus()
    elif k == "r": current().reload()
    elif k == "d": bookmark()
    else: return False
    return True

# Webseiten einsperren (bei WebKit 4.1 standardmaessig aus), aber nur wenn das System es erlaubt
import shutil, subprocess
if shutil.which("bwrap") and subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "true"], capture_output=True).returncode == 0:
    WebKit2.WebContext.get_default().set_sandbox_enabled(True)
colors()
win = Gtk.Window(title="Bonbon Web"); win.set_default_size(1000, 640); win.set_icon_name("web-browser"); win.connect("destroy", Gtk.main_quit); win.connect("key-press-event", key)
box = Gtk.Box(orientation=1); win.add(box); bar = Gtk.Box(spacing=4, margin=4); box.add(bar)
for name, action in (("go-previous", lambda: current().go_back()), ("go-next", lambda: current().go_forward()), ("view-refresh", lambda: current().reload())):
    b = Gtk.Button.new_from_icon_name(name, Gtk.IconSize.BUTTON); b.connect("clicked", lambda _, a=action: a()); bar.add(b)
url = Gtk.Entry(); url.connect("activate", lambda e: (current().load_uri(address(e.get_text())), current().grab_focus())); bar.pack_start(url, True, True, 0)
plus = Gtk.Button.new_from_icon_name("tab-new", Gtk.IconSize.BUTTON); plus.connect("clicked", lambda _: add(START)); bar.add(plus)
more = Gtk.Button.new_from_icon_name("user-bookmarks", Gtk.IconSize.BUTTON); more.connect("clicked", listing); bar.add(more)
book = Gtk.Notebook(scrollable=True); book.connect("switch-page", lambda *_: GLib.idle_add(show)); box.pack_start(book, True, True, 0)
WebKit2.WebContext.get_default().connect("download-started", download)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
for a in args or [START]: add(a if "://" in a else GLib.filename_to_uri(os.path.abspath(a), None) if os.path.exists(a) else address(a))
win.show_all(); Gtk.main()
