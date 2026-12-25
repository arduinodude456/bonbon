#!/usr/bin/env python3
"""Bonbon Anmeldebildschirm (LightDM-Greeter)"""
import time
from common import *
gi.require_version("LightDM", "1")
from gi.repository import LightDM
theme()
g = LightDM.Greeter(); state = {"user": None, "pw": None}
win = Gtk.Window(); win.set_decorated(False); win.get_style_context().add_class("desktop")
scr = Gdk.Screen.get_default(); win.set_default_size(scr.get_width(), scr.get_height())
css = Gtk.CssProvider(); css.load_from_data(b".login { background:#2b2b2e; border-radius:18px; padding:26px; } .login label { color:#eee; } .clock { color:white; font-size:40pt; text-shadow:0 2px 6px black; }")
Gtk.StyleContext.add_provider_for_screen(scr, css, 800)
root = Gtk.Box(orientation=1, spacing=18, halign=3, valign=3)
clock = Gtk.Label(); clock.get_style_context().add_class("clock"); root.add(clock)
def tick(): clock.set_text(time.strftime("%H:%M")); return True
tick(); GLib.timeout_add_seconds(5, tick)
card = Gtk.Box(orientation=1, spacing=12); card.get_style_context().add_class("login"); root.add(card)
card.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 72, 72)))
users = Gtk.Box(spacing=8, halign=3); card.add(users)
who = Gtk.Label(); card.add(who)
pw = Gtk.Entry(visibility=False, placeholder_text="Passwort", width_chars=24); card.add(pw)
go = Gtk.Button(label="Anmelden"); card.add(go)
info = Gtk.Label(); card.add(info)
def busy(b): pw.set_sensitive(not b); go.set_sensitive(not b)
def pick(name, shown):
    state.update(user=name, pw=None); who.set_text(shown); pw.set_text(""); info.set_text(""); pw.grab_focus()
def login(*_):
    if not state["user"]: return
    state["pw"] = pw.get_text(); busy(True); info.set_text("Anmelden …")
    if g.get_in_authentication(): g.cancel_authentication()
    g.authenticate(state["user"])
def prompt(_, text, kind):
    if state["pw"] is not None: g.respond(state["pw"]); state["pw"] = None
def done(_):
    if g.get_is_authenticated():
        try: g.start_session_sync("bonbon"); return
        except GLib.Error as e: info.set_text(str(e))
    else: info.set_text("Falsches Passwort")
    busy(False); pw.set_text(""); pw.grab_focus()
g.connect("show-prompt", prompt); g.connect("authentication-complete", done)
g.connect_to_daemon_sync()
people = LightDM.UserList.get_instance().get_users()
for u in people:
    name, shown = u.get_name(), u.get_display_name() or u.get_name()
    users.add(button(shown, "avatar-default", lambda n=name, s=shown: pick(n, s), 48, vertical=True))
if people: pick(people[0].get_name(), people[0].get_display_name() or people[0].get_name())
pw.connect("activate", login); go.connect("clicked", login)
power = Gtk.Box(spacing=12, halign=3)
power.add(button("Neustart", "system-reboot", lambda: LightDM.restart())); power.add(button("Ausschalten", "system-shutdown", lambda: LightDM.shutdown()))
root.add(power); win.add(root); win.show_all(); pw.grab_focus(); Gtk.main()
