#!/usr/bin/env python3
"""Einfuehrung: gefuehrter erster Start, jederzeit ueberspringbar und spaeter wiederholbar (Menue: Einfuehrung)"""
from common import *
from i18n import tr

win = window(tr("Willkommen bei Bonbon"), 520, 470)
stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=200)
pages = []
def page(heading):
    b = Gtk.Box(orientation=1, spacing=12, margin=24); name = str(len(pages)); stack.add_named(b, name); pages.append(name)
    l = Gtk.Label(); l.set_markup("<big><b>%s</b></big>" % GLib.markup_escape_text(heading)); b.add(l); return b
def text(box, t): box.add(Gtk.Label(label=t, xalign=0, wrap=True, max_width_chars=48))
def row(box, t, w):
    r = Gtk.Box(spacing=12); r.add(Gtk.Label(label=t, xalign=0)); w.set_valign(Gtk.Align.CENTER); r.pack_end(w, False, False, 0); box.add(r)
def combo(box, t, items, active, cb):
    c = Gtk.ComboBoxText()
    for i, n in items: c.append(i, n)
    c.set_active_id(active); c.connect("changed", lambda c: cb(c.get_active_id())); row(box, t, c)

p = page(tr("Willkommen bei Bonbon!"))
p.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 96, 96)))
text(p, "In drei kurzen Schritten richtest du Bonbon ein. Du kannst jederzeit überspringen und die Einführung später im Menü unter „Einführung“ nachholen.")

p = page("Aussehen")
combo(p, tr("Farbe"), [(n, n) for n in PALETTES], load()["palette"], set_palette)
combo(p, tr("Leiste"), [("0", tr("Unten")), ("1", tr("Oben"))], str(int(load()["panel_top"])), lambda v: save(panel_top=v == "1"))
def night(v): save(night=v); apply_screen()
combo(p, tr("Nachtlicht"), [("off", tr("Aus")), ("on", tr("An")), ("auto", "Abends")], load()["night"], night)

p = page("Internet")
text(p, "Verbinde dich mit deinem WLAN. Mit Kabel ist nichts zu tun.")
wlan = Gtk.Button(label="Verbinden …")
wlan.connect("clicked", lambda *_: app_args("settings", "WLAN"))
row(p, "WLAN", wlan)
def app_args(name, *args): subprocess.Popen([sys.executable, os.path.join(BASE, "shell", name + ".py"), *args])

p = page("So geht's")
for t in ("Windows-Taste: Menü", "Windows + Leertaste: suchen und Befehle", "Maus an den oberen Rand: Pfeil herunterziehen für Uhr, Wetter und Notizen",
          "Glocke links in der Leiste: Benachrichtigungen", "Alt+Tab: Fenster wechseln", "Strg+Umschalt+Esc: Task-Manager", "Druck: Bildschirmfoto"):
    text(p, "•  " + t)

# unten: Ueberspringen (auf jeder Seite), Zurueck, Weiter
bar = Gtk.Box(spacing=8, margin=16)
skip = Gtk.Button(label="Überspringen"); skip.connect("clicked", lambda *_: Gtk.main_quit()); bar.pack_start(skip, False, False, 0)
def go(n):
    stack.set_visible_child_name(pages[n]); back.set_sensitive(n > 0); nxt.set_label(tr("Los geht's") if n == len(pages) - 1 else "Weiter")
def step(d):
    n = pages.index(stack.get_visible_child_name()) + d
    if n >= len(pages): return Gtk.main_quit()
    go(max(0, n))
nxt = Gtk.Button(); nxt.get_style_context().add_class("suggested-action"); nxt.connect("clicked", lambda *_: step(1)); bar.pack_end(nxt, False, False, 0)
back = Gtk.Button(label="Zurück"); back.connect("clicked", lambda *_: step(-1)); bar.pack_end(back, False, False, 0)
root = Gtk.Box(orientation=1); root.pack_start(stack, True, True, 0); root.add(bar)
win.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (Gtk.main_quit() or True))
save(welcomed=True)   # auch Schliessen zaehlt als gesehen: die Einfuehrung draengt sich nie ein zweites Mal auf
win.add(root); win.show_all(); go(0); nxt.grab_focus(); Gtk.main()
