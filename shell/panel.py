#!/usr/bin/env python3
"""Leiste, Menü und Desktop im Cinnamon-Stil"""
import time, subprocess
from common import *
gi.require_version("Wnck", "3.0")
from gi.repository import Wnck
theme()
scr = Gdk.Screen.get_default(); W, H = scr.get_width(), scr.get_height(); P = 44
APPS = [("Dateien","system-file-manager",lambda: app("files")), ("AppStore","softwarecenter",lambda: app("store")),
        ("Einstellungen","preferences-system",lambda: app("settings")),
        ("Internet","web-browser",lambda: run(["epiphany-browser"])), ("Schreiben","x-office-document",lambda: run(["abiword"]))]
if "boot=live" in open("/proc/cmdline").read():
    APPS.insert(0, ("Bonbon installieren","drive-harddisk",lambda: app("installer")))
APPS.append(("Videos & Musik","multimedia-video-player",lambda: run(["mpv","--player-operation-mode=pseudo-gui"])))
def run(cmd):
    try: subprocess.Popen(cmd)
    except FileNotFoundError: message(None, "Das Programm ist noch nicht installiert.")
def win(cls, hint, x, y, w, h):
    o = Gtk.Window(); o.set_decorated(False); o.set_type_hint(hint); o.get_style_context().add_class(cls)
    o.set_size_request(w, h); o.move(x, y); return o
# Desktop
desk = win("desktop", Gdk.WindowTypeHint.DESKTOP, 0, 0, W, H)
col = Gtk.Box(orientation=1, spacing=10, halign=1, valign=1, margin=16)
for n, ic, cb in [a for a in APPS if a[0] in ("Bonbon installieren","Dateien","AppStore","Einstellungen")]:
    b = button(n, ic, cb, 48, True); b.set_size_request(104, -1); col.add(b)
desk.add(col); desk.show_all()
# Startmenü
menu = win("menu", Gdk.WindowTypeHint.POPUP_MENU, 6, H-P-440, 320, 434)
menu.set_keep_above(True)
box = Gtk.Box(orientation=1, spacing=3, margin=8)
search = Gtk.SearchEntry(placeholder_text="Suchen …"); box.add(search)
lst = Gtk.Box(orientation=1); sc = Gtk.ScrolledWindow(vexpand=True); sc.add(lst); box.add(sc)
def fill(*_):
    for c in lst.get_children(): c.destroy()
    q = search.get_text().lower()
    items = list(APPS)
    for a in Gio.AppInfo.get_all():
        if a.should_show() and a.get_display_name() not in [i[0] for i in items]:
            items.append((a.get_display_name(), a.get_icon(), lambda a=a: a.launch([], None)))
    for n, ic, cb in items:
        if q not in n.lower(): continue
        if not isinstance(ic, str):
            ic = Gtk.Image.new_from_gicon(ic, 5) if ic else icon("application-x-executable"); ic.set_pixel_size(28)
        lst.add(button(n, ic, lambda cb=cb: (menu.hide(), cb()), 28))
    lst.show_all()
search.connect("search-changed", fill)
def power(cmd, text):
    menu.hide()
    if confirm(None, text): run(cmd)
foot = Gtk.Box(homogeneous=True)
foot.add(button("Neustart", "system-reboot", lambda: power(["systemctl","reboot"], "Jetzt neu starten?")))
foot.add(button("Ausschalten", "system-shutdown", lambda: power(["systemctl","poweroff"], "Jetzt ausschalten?")))
box.add(foot); menu.add(box)
def toggle():
    if menu.get_visible(): menu.hide()
    else: search.set_text(""); fill(); menu.show_all(); menu.present(); search.grab_focus()
menu.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (menu.hide() or True))
# Leiste
bar = win("panel", Gdk.WindowTypeHint.DOCK, 0, H-P, W, P)
row = Gtk.Box(spacing=4, margin_start=4, margin_end=8)
lg = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 30, 30))
row.add(button("Menü", lg, toggle))
for n, ic, cb in [a for a in APPS if a[0] in ("Dateien","AppStore","Einstellungen","Internet")]:
    b = button("", ic, cb, 28); b.set_tooltip_text(n); row.add(b)
row.add(Gtk.Separator(orientation=1, margin=8))
tasks = Gtk.Box(spacing=3); row.pack_start(tasks, True, True, 0)
clock = Gtk.Label(); row.pack_end(clock, False, False, 0)
def tick(): clock.set_text(time.strftime("%H:%M  ·  %d.%m.")); return True
tick(); GLib.timeout_add_seconds(5, tick)
ws = Wnck.Screen.get_default()
def refresh(*_):
    for c in tasks.get_children(): c.destroy()
    for w in ws.get_windows():
        if w.is_skip_tasklist(): continue
        def click(w=w):
            t = Gtk.get_current_event_time()
            if w == ws.get_active_window() and not w.is_minimized(): w.minimize()
            else: w.activate(t)
        im = Gtk.Image.new_from_pixbuf(w.get_mini_icon())
        name = w.get_name()
        b = button(name if len(name) < 24 else name[:22] + "…", im, click)
        if w == ws.get_active_window(): b.get_style_context().add_class("active")
        tasks.add(b)
    tasks.show_all()
ws.connect("window-opened", refresh); ws.connect("window-closed", refresh); ws.connect("active-window-changed", refresh)
bar.add(row); bar.show_all()
Gtk.main()
