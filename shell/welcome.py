#!/usr/bin/env python3
"""Willkommensfenster beim ersten Start"""
from common import *
from i18n import tr

win = window(tr("Willkommen bei Bonbon"), 480, 420)
box = Gtk.Box(orientation=1, spacing=12, margin=20)
box.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 80, 80)))
title = Gtk.Label(); title.set_markup(tr("<big><b>Willkommen bei Bonbon!</b></big>")); box.add(title)

def row(text, w):
    r = Gtk.Box(spacing=12); r.add(Gtk.Label(label=text, xalign=0)); w.set_valign(Gtk.Align.CENTER); r.pack_end(w, False, False, 0); box.add(r)

def combo(text, items, active, cb):
    c = Gtk.ComboBoxText()
    for i, t in items: c.append(i, t)
    c.set_active_id(active); c.connect("changed", lambda c: cb(c.get_active_id())); row(text, c)

combo(tr("Farbe"), [(n, n) for n in PALETTES], load()["palette"], set_palette)
combo(tr("Leiste"), [("0", tr("Unten")), ("1", tr("Oben"))], str(int(load()["panel_top"])), lambda v: save(panel_top=v == "1"))
def night(v): save(night=v); apply_screen()
combo(tr("Nachtlicht"), [("off", tr("Aus")), ("on", tr("An")), ("auto", "Abends")], load()["night"], night)
wlan = Gtk.Button(label="Verbinden …")
wlan.connect("clicked", lambda *_: subprocess.Popen([sys.executable, os.path.join(BASE, "shell", "settings.py"), "WLAN"]))
row("WLAN", wlan)
tips = Gtk.Label(xalign=0, wrap=True, label="Windows-Taste: Menü\nAlt+Tab: Fenster wechseln\nStrg+Umschalt+Esc: Task-Manager\nDruck: Bildschirmfoto (mit Umschalt: Ausschnitt)")
box.add(tips)
done = button(tr("Los geht's"), "emblem-ok", Gtk.main_quit)
done.get_style_context().add_class("suggested-action"); box.pack_end(done, False, False, 0)
save(welcomed=True)
win.add(box); win.show_all(); Gtk.main()
