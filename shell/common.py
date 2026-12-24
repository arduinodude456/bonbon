import os, sys, subprocess, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(BASE, "assets", "bonbon.svg")
CSS = b"""
window, dialog { background:#f5f5f7; color:#222; font-family:Ubuntu; font-size:11pt; }
headerbar, .toolbar { background:#e9e9ed; border-bottom:1px solid #d4d4da; padding:6px; }
button { border-radius:7px; padding:5px 10px; }
.suggested-action { background:#e83e8c; color:white; border-color:#c92f75; text-shadow:none; }
.sidebar { background:#ececf0; } .sidebar row { padding:7px 10px; }
row:selected, iconview:selected { background:#e83e8c; color:white; }
.card { background:white; border:1px solid #dcdce2; border-radius:10px; padding:10px; }
window.panel { background:#2b2b2e; color:#eee; }
.panel button { background:transparent; border:none; box-shadow:none; color:#eee; text-shadow:none; }
.panel button:hover { background:#45454a; }
.panel button.active { background:#45454a; border-bottom:2px solid #e83e8c; }
window.menu { background:#2b2b2e; color:#eee; border:1px solid #555; }
.menu button { background:transparent; border:none; box-shadow:none; color:#eee; text-shadow:none; }
.menu button:hover { background:#e83e8c; }
window.desktop { background:linear-gradient(135deg,#3a1c4a,#8a2d6b 55%,#f06c9b); }
.desktop button { background:transparent; border:none; box-shadow:none; color:white; text-shadow:0 1px 3px black; }
.desktop button:hover { background:alpha(white,0.18); }
"""
def theme():
    s = Gtk.Settings.get_default()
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
