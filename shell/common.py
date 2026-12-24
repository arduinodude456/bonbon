import os, sys, subprocess, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(BASE, "assets", "bonbon.svg")
CSS = b"""
window, dialog { font-family:Ubuntu; font-size:11pt; }
.card { background:white; border:2px solid #f3c4da; border-radius:18px; padding:10px 14px; }
window.panel { background:#2b2b2e; color:#eee; }
.panel button, .menu button, .desktop button { background:transparent; border:none; color:#eee; margin:0; border-radius:10px; }
.panel button:hover { background:#45454a; }
.panel button.active { background:#45454a; border-bottom:3px solid #e83e8c; }
window.menu { background:#2b2b2e; color:#eee; border:1px solid #555; }
.menu button:hover { background:#e83e8c; }
.menu button.sel { background:#4a4a50; border-left:3px solid #e83e8c; }
.menu entry { background:#3c3c41; color:white; border-color:#555; }
window.desktop { background:linear-gradient(135deg,#3a1c4a,#8a2d6b 55%,#f06c9b); }
.desktop button { color:white; text-shadow:0 1px 3px black; }
.desktop button:hover { background:alpha(white,0.18); }
"""
def theme():
    s = Gtk.Settings.get_default(); s.set_property("gtk-theme-name", "Bonbon")
    t = Gtk.CssProvider(); t.load_from_path(os.path.join(BASE, "theme", "gtk.css"))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), t, 500)
    s.set_property("gtk-icon-theme-name", "Papirus"); s.set_property("gtk-font-name", "Ubuntu 11")
    p = Gtk.CssProvider(); p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 600)
def icon(name, size=24):
    i = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.DIALOG); i.set_pixel_size(size); return i
def app(name):
    subprocess.Popen([sys.executable, os.path.join(BASE, "shell", name + ".py")])
def button(text, ic, cb, size=24, vertical=False):
    b = Gtk.Button(); box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else 0, spacing=8)
    box.add(icon(ic, size) if isinstance(ic, str) else ic)
    if text:
        l = Gtk.Label(label=text, xalign=0.5 if vertical else 0); box.add(l)
    b.add(box); b.connect("clicked", lambda *_: cb()); return b
def window(title, w=760, h=500):
    theme(); win = Gtk.Window(title=title); win.set_default_size(w, h); win.connect("destroy", Gtk.main_quit); return win
def confirm(parent, text):
    d = Gtk.MessageDialog(transient_for=parent, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL, text=text)
    r = d.run(); d.destroy(); return r == Gtk.ResponseType.OK
def message(parent, text):
    d = Gtk.MessageDialog(transient_for=parent, buttons=Gtk.ButtonsType.OK, text=text); d.run(); d.destroy()

# ---- Einstellungen auf der Festplatte ----
import json
CONF = os.path.expanduser("~/.config/bonbon"); FILE = os.path.join(CONF, "settings.json")
DEFAULTS = {"panel_top": False, "panel_size": 44, "pinned": ["files","store","settings","web"], "desktop": ["files","store","settings"],
    "favorites": ["web","files","write","media"], "menu_label": True, "show_date": True, "clock_seconds": False, "wallpaper": "",
    "layout": "de", "repeat_delay": 500, "repeat_rate": 30, "mouse_speed": 0.0, "natural_scroll": False, "tap": True, "blank": 0, "lefty": False}
def load():
    try:
        with open(FILE) as f: return {**DEFAULTS, **json.load(f)}
    except (OSError, ValueError): return dict(DEFAULTS)
def save(**kw):
    c = load(); c.update(kw); os.makedirs(CONF, exist_ok=True)
    with open(FILE + ".tmp", "w") as f: json.dump(c, f)
    os.replace(FILE + ".tmp", FILE)
def apply_input(c=None):
    """Tastatur, Maus, Touchpad und Bildschirmschoner anwenden"""
    c = c or load()
    def run(*a):
        try: return subprocess.run(a, capture_output=True, text=True).stdout
        except OSError: return ""
    run("setxkbmap", c["layout"]); run("xset", "r", "rate", str(int(c["repeat_delay"])), str(int(c["repeat_rate"])))
    if c["blank"]: run("xset", "+dpms"); run("xset", "s", str(c["blank"]*60)); run("xset", "dpms", "0", "0", str(c["blank"]*60))
    else: run("xset", "s", "off", "-dpms")
    run("xmodmap", "-e", "pointer = %s" % ("3 2 1" if c["lefty"] else "1 2 3"))
    for dev in run("xinput", "list", "--id-only").split():
        for prop, val in (("libinput Accel Speed", c["mouse_speed"]), ("libinput Natural Scrolling Enabled", int(c["natural_scroll"])), ("libinput Tapping Enabled", int(c["tap"]))):
            run("xinput", "set-prop", dev, prop, str(val))
