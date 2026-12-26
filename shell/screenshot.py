#!/usr/bin/env python3
"""Bildschirmfoto: screenshot.py full | area"""
import sys, time
from common import *
from i18n import tr

theme()
root = Gdk.get_default_root_window()
shot = Gdk.pixbuf_get_from_window(root, 0, 0, root.get_width(), root.get_height())

def keep(pix):
    d = os.path.expanduser("~/Bilder/Bildschirmfotos"); os.makedirs(d, exist_ok=True)
    base = os.path.join(d, "Foto " + time.strftime("%Y-%m-%d %H-%M-%S")); path = base + ".png"; i = 2
    while os.path.exists(path): path = "%s (%d).png" % (base, i); i += 1
    try:
        pix.savev(path, "png", [], [])
        notify(tr("Bildschirmfoto gespeichert"), "Bilder → Bildschirmfotos", "applets-screenshooter")
    except GLib.Error as e: notify(tr("Bildschirmfoto fehlgeschlagen"), e.message, "dialog-error")

if "area" not in sys.argv:
    keep(shot); sys.exit()

start = end = None
win = Gtk.Window(type=Gtk.WindowType.POPUP); win.set_default_size(shot.get_width(), shot.get_height()); win.move(0, 0)
area = Gtk.DrawingArea(); win.add(area)
area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK)

def rect():
    x, y = min(start[0], end[0]), min(start[1], end[1])
    return x, y, abs(start[0] - end[0]), abs(start[1] - end[1])

def draw(_, cr):
    Gdk.cairo_set_source_pixbuf(cr, shot, 0, 0); cr.paint()
    cr.set_source_rgba(0, 0, 0, 0.45); cr.paint()
    if start and end:
        x, y, w, h = rect()
        Gdk.cairo_set_source_pixbuf(cr, shot, 0, 0); cr.rectangle(x, y, w, h); cr.fill()
        cr.set_source_rgb(0.91, 0.24, 0.55); cr.set_line_width(2); cr.rectangle(x, y, w, h); cr.stroke()

def press(_, e):
    global start, end
    if e.button != 1: return Gtk.main_quit()
    start = end = (int(e.x), int(e.y))

def motion(_, e):
    global end
    if start: end = (int(e.x), int(e.y)); area.queue_draw()

def release(_, e):
    if not start or e.button != 1: return
    x, y, w, h = rect()
    x, y = max(0, x), max(0, y); w, h = min(w, shot.get_width() - x), min(h, shot.get_height() - y)
    win.hide()
    if w > 4 and h > 4: keep(shot.new_subpixbuf(x, y, w, h))
    Gtk.main_quit()

area.connect("draw", draw); area.connect("button-press-event", press)
area.connect("motion-notify-event", motion); area.connect("button-release-event", release)
win.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and Gtk.main_quit())
win.show_all()
seat = Gdk.Display.get_default().get_default_seat()
def grab(tries=20):
    cursor = Gdk.Cursor.new_from_name(win.get_display(), "crosshair")
    if seat.grab(win.get_window(), Gdk.SeatCapabilities.ALL, True, cursor, None, None) == Gdk.GrabStatus.SUCCESS: return
    if tries: GLib.timeout_add(100, grab, tries - 1)      # Taste noch gedrueckt
    else: Gtk.main_quit()
grab()
Gtk.main()
