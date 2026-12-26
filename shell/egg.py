#!/usr/bin/env python3
"""Easter Egg: Strg + beide Alt-Tasten + G"""
from common import *

win = Gtk.Window(type=Gtk.WindowType.POPUP)
scr = Gdk.Screen.get_default()
W, H = scr.get_width(), scr.get_height()
win.set_default_size(W, H); win.move(0, 0)
area = Gtk.DrawingArea(); win.add(area)

def draw(_, cr):
    cr.set_source_rgb(0, 0, 0); cr.paint()
    cr.select_font_face("Ubuntu", 0, 1)     # normal, fett
    cr.set_font_size(100)
    lines = ["FUCK OFF", "GOOGLE"]
    size = min(100 * W * 0.9 / max(cr.text_extents(t).width for t in lines), H * 0.36)
    cr.set_font_size(size); cr.set_source_rgb(1, 1, 1)
    for n, t in enumerate(lines):
        e = cr.text_extents(t)
        cr.move_to((W - e.width) / 2 - e.x_bearing, H * (0.46 + 0.36 * n))
        cr.show_text(t)

area.connect("draw", draw)
# Klick, Taste oder 5 Sekunden schliessen es wieder
win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
win.connect("button-press-event", Gtk.main_quit)
win.connect("key-press-event", Gtk.main_quit)
win.show_all()
seat = Gdk.Display.get_default().get_default_seat()
GLib.timeout_add(300, lambda: seat.grab(win.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) and False)
GLib.timeout_add_seconds(5, Gtk.main_quit)
Gtk.main()
