#!/usr/bin/env python3
"""Bonbon Einstellungen"""
import subprocess, shutil, os, platform
from common import *
CONF = os.path.expanduser("~/.config/bonbon"); os.makedirs(CONF, exist_ok=True)
win = window("Einstellungen", 700, 440)
def sh(*c):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception: return ""
def start(*c):
    if shutil.which(c[0]): subprocess.Popen(c)
    else: message(win, "Ist auf diesem System nicht verfügbar.")
stack = Gtk.Stack(); side = Gtk.StackSidebar(stack=stack); side.set_size_request(170, -1)
def page(name):
    b = Gtk.Box(orientation=1, spacing=12, margin=20); stack.add_titled(b, name, name)
    l = Gtk.Label(xalign=0); l.set_markup("<big><b>%s</b></big>" % name); b.add(l); return b
def text(b, t): b.add(Gtk.Label(label=t, xalign=0, wrap=True))
p = page("Bildschirm"); text(p, "Farben umkehren (für deinen defekten Bildschirm)")
sw = Gtk.Switch(halign=1, active=not os.path.exists(CONF + "/no-invert")); p.add(sw)
def inv(s, _):
    if s.get_active():
        if os.path.exists(CONF + "/no-invert"): os.remove(CONF + "/no-invert")
    else: open(CONF + "/no-invert", "w").close()
    if shutil.which("bonbon-invert"): subprocess.Popen(["bonbon-invert"])
sw.connect("notify::active", inv)
p = page("WLAN")
nets = Gtk.ComboBoxText(); pw = Gtk.Entry(placeholder_text="Passwort", visibility=False); wst = Gtk.Label(xalign=0)
def scan():
    nets.remove_all(); seen = set()
    for n in sh("nmcli","-t","-f","SSID","dev","wifi","list").splitlines():
        n = n.replace("\\:", ":")
        if n and n not in seen: seen.add(n); nets.append(n, n)
    nets.set_active(0); wst.set_text("" if seen else "Kein WLAN gefunden.")
def connect():
    n = nets.get_active_id()
    if not n: return
    cmd = ["nmcli","dev","wifi","connect",n] + (["password",pw.get_text()] if pw.get_text() else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    wst.set_text("Verbunden!" if r.returncode == 0 else "Verbindung fehlgeschlagen. Passwort prüfen.")
p.add(nets); p.add(pw); p.add(button("Verbinden", "network-wireless", connect)); p.add(button("Neu suchen", "view-refresh", scan)); p.add(wst); scan()
p = page("Ton"); text(p, "Lautstärke")
vol = Gtk.Scale.new_with_range(0, 0, 100, 5); p.add(vol); vol.set_value(70)
vol.connect("value-changed", lambda s: shutil.which("amixer") and sh("amixer", "-q", "sset", "Master", "%d%%" % s.get_value(), "unmute"))
p = page("Tastatur")
for n, code in [("Deutsch", "de"), ("Englisch (US)", "us")]:
    p.add(button(n, "input-keyboard", lambda c=code: start("setxkbmap", c)))
p = page("Info")
p.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 96, 96)))
st = shutil.disk_usage("/")
text(p, "Bonbon 0.1\nLinux %s\nSpeicher frei: %.1f von %.1f GB" % (platform.release(), st.free/1e9, st.total/1e9))
root = Gtk.Box(); root.add(side); root.pack_start(stack, True, True, 0); win.add(root); win.show_all(); Gtk.main()
