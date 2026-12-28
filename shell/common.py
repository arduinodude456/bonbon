import os, sys, subprocess, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(BASE, "assets", "bonbon.svg")
CSS = b"""
window, dialog { font-family:Ubuntu; font-size:11pt; }
.card { background:white; border:2px solid #f3c4da; border-radius:18px; padding:10px 14px; }
.category { background:transparent; border-color:transparent; padding:8px 4px; }
.quick .tile { padding:10px 4px 8px; }
.quick .tile:checked, .quick .tile.on { background:#e83e8c; border-color:#b9246a; color:white; }
.quick .tile:hover:checked, .quick .tile.on:hover { background:#d6337d; }
.quick .sub { font-size:9pt; opacity:0.8; }
.quick .sliders { background:white; border:2px solid #f3c4da; border-radius:18px; padding:8px 12px; }
.quick scale { padding:12px 10px; }
.quick scale slider { border-radius:50%; }
.quick .tile, .quick .tile:active, .quick .tile:checked { margin:0; border-bottom-width:4px; }
.desklet { background:transparent; }
window.panel { background:#2b2b2e; color:#eee; }
.panel button, .menu button, .desktop button { background:transparent; border:none; color:#eee; margin:0; border-radius:10px; }
.panel button:hover { background:#45454a; }
.panel button.active { background:#45454a; border-bottom:3px solid #e83e8c; }
window.menu { background:#2b2b2e; color:#eee; border:1px solid #555; }
.menu button:hover { background:#e83e8c; }
.menu button.sel { background:#4a4a50; border-left:3px solid #e83e8c; }
.menu entry { background:#3c3c41; color:white; border-color:#555; }
.dicon { border-radius:12px; padding:4px; color:white; text-shadow:0 1px 3px black; }
.dicon.sel { background:alpha(#e83e8c,0.55); }
.places button { background:transparent; border-color:transparent; box-shadow:none; }
.places button:hover { background:alpha(#e83e8c,0.15); }
.band { background:alpha(#e83e8c,0.25); border:1px solid #ff8ac1; }
window.desktop { background:linear-gradient(135deg,#3a1c4a,#8a2d6b 55%,#f06c9b); }
.desktop button { color:white; text-shadow:0 1px 3px black; }
.desktop button:hover { background:alpha(white,0.18); }
"""
import colorsys, re
# Name -> (Farbton, Saettigungsfaktor); None = Original
PALETTES = {"Himbeere": None, "Blaubeere": (0.60, 1.0), "Apfel": (0.33, 0.8), "Orange": (0.07, 1.0), "Traube": (0.76, 0.9), "Minze": (0.47, 0.85), "Lakritz": (0.62, 0.15)}
# Fenstersymbole fuer die Taskleiste, nach Name des Skripts
ICONS = {"files": "system-file-manager", "store": "system-software-install", "settings": "preferences-system", "terminal": "utilities-terminal",
         "tasks": "utilities-system-monitor", "updates": "system-software-update", "intranet": "network-wireless", "webify": "applications-internet",
         "dchat": "internet-chat", "browser": "web-browser", "installer": "drive-harddisk", "sorter": "edit-clear", "ki": "applications-science"}
_icon = ICONS.get(os.path.splitext(os.path.basename(sys.argv[0]))[0])
if _icon: Gtk.Window.set_default_icon_name(_icon)
def recolor(css, name):
    p = PALETTES.get(name)
    if not p: return css
    def one(m):
        h, l, s = colorsys.rgb_to_hls(*[int(m[0][i:i+2], 16) / 255 for i in (1, 3, 5)])
        if not (h > 0.72 and s > 0.1): return m[0]
        r = colorsys.hls_to_rgb((p[0] + h - 0.92) % 1, l, s * p[1])
        return "#%02x%02x%02x" % tuple(round(x * 255) for x in r)
    return re.sub("#[0-9a-fA-F]{6}", one, css)
_providers = []
def colors():
    """Palette auf diese App anwenden"""
    name = load()["palette"]
    with open(os.path.join(BASE, "theme", "gtk.css")) as f: base = f.read()
    screen = Gdk.Screen.get_default()
    for old in _providers: Gtk.StyleContext.remove_provider_for_screen(screen, old)
    _providers.clear()
    for text, prio in ((base, 500), (CSS.decode(), 600)):
        p = Gtk.CssProvider(); p.load_from_data(recolor(text, name).encode())
        Gtk.StyleContext.add_provider_for_screen(screen, p, prio); _providers.append(p)
def set_palette(name):
    """Palette speichern, auch fuer Fensterrahmen und fremde Programme"""
    with open(os.path.join(BASE, "theme", "gtk.css")) as f: base = f.read()
    d = os.path.expanduser("~/.themes/Bonbon/gtk-3.0"); os.makedirs(d, exist_ok=True)
    with open(d + "/gtk.css", "w") as f: f.write('@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");\n' + recolor(base, name))
    d4 = os.path.expanduser("~/.themes/Bonbon/gtk-4.0"); os.makedirs(d4, exist_ok=True)
    with open(d4 + "/gtk.css", "w") as f: f.write('@import url("resource:///org/gtk/libgtk/theme/Default/Default-light.css");\n' + recolor(base, name))
    os.makedirs(CONF, exist_ok=True)
    with open(CONF + "/accent", "w") as f: f.write(recolor("#e83e8c", name))
    save(palette=name); colors()
def theme():
    s = Gtk.Settings.get_default(); s.set_property("gtk-theme-name", "Bonbon")
    s.set_property("gtk-icon-theme-name", "Bonbon-Icons"); s.set_property("gtk-cursor-theme-name", "Bonbon"); s.set_property("gtk-font-name", "Ubuntu 11")
    colors()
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
import json, time
CONF = os.path.expanduser("~/.config/bonbon"); FILE = os.path.join(CONF, "settings.json")
DEFAULTS = {"migrated": 0, "palette": "Himbeere", "panel_top": False, "panel_size": 44, "pinned": ["files","store","settings","web"], "desktop": ["files","store","settings"],
    "favorites": ["web","files","write","media"], "menu_label": True, "show_date": True, "clock_seconds": False, "wallpaper": "",
    "layout": "de", "repeat_delay": 500, "repeat_rate": 30, "mouse_speed": 0.0, "natural_scroll": False, "tap": True, "blank": 0, "lefty": False,
    "edge": False, "lang": "de", "effect": "off", "dropdown": True, "widgets": ["clock", "weather", "calendar", "news", "system", "notes"], "city": "", "feed": "", "night": "off", "brightness": 100, "welcomed": False, "icon_size": 48, "icons_right": False, "icons_grid": True, "menu_fx": "standard"}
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
def is_night(c):
    h = time.localtime().tm_hour
    return c["night"] == "on" or (c["night"] == "auto" and (h >= 20 or h < 7))
def apply_screen(c=None):
    """Helligkeit und Nachtlicht in ~/.config/bonbon/screen schreiben und anwenden"""
    c = c or load(); b = max(30, min(100, int(c["brightness"])))
    r, g, bl = (100, 84, 64) if is_night(c) else (100, 100, 100)
    os.makedirs(CONF, exist_ok=True)
    with open(CONF + "/screen", "w") as f: f.write("%d %d %d\n" % (r * b // 100, g * b // 100, bl * b // 100))
    try: subprocess.run(["bonbon-invert"])
    except OSError: pass
def notify(title, text="", icon_name="dialog-information"):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
            GLib.Variant("(susssasa{sv}i)", ("Bonbon", 0, icon_name, title, text, [], {}, -1)), None, Gio.DBusCallFlags.NONE, 2000, None)
    except GLib.Error: pass
