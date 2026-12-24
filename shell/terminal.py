#!/usr/bin/env python3
"""Bonbon Terminal"""
from common import *
gi.require_version("Vte", "2.91")
from gi.repository import Vte
win = window("Terminal", 720, 440)
t = Vte.Terminal(); t.set_scrollback_lines(5000)
def col(h):
    c = Gdk.RGBA(); c.parse(h); return c
t.set_colors(col("#f5e9f0"), col("#2b2b2e"), None)
t.spawn_async(Vte.PtyFlags.DEFAULT, os.path.expanduser("~"), ["/bin/bash"], None, GLib.SpawnFlags.DEFAULT, None, None, -1, None, None)
t.connect("child-exited", lambda *_: Gtk.main_quit())
def key(_, e):
    ctrl_shift = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
    if e.state & ctrl_shift == ctrl_shift:
        if e.keyval in (Gdk.KEY_C, Gdk.KEY_c): t.copy_clipboard_format(Vte.Format.TEXT); return True
        if e.keyval in (Gdk.KEY_V, Gdk.KEY_v): t.paste_clipboard(); return True
t.connect("key-press-event", key)
sc = Gtk.ScrolledWindow(); sc.add(t); win.add(sc); win.show_all(); t.grab_focus(); Gtk.main()
