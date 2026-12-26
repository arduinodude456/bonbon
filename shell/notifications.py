"""Benachrichtigungen (org.freedesktop.Notifications): Karten unten rechts"""
from common import *

XML = """<node><interface name="org.freedesktop.Notifications">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
</interface></node>"""

cards = {}      # Nummer -> (Fenster, Timer)
last = [0]

def arrange():
    scr = Gdk.Screen.get_default(); c = load()
    y = c["panel_size"] + 8 if c["panel_top"] else scr.get_height() - c["panel_size"] - 8
    for win, _ in reversed(list(cards.values())):
        h = win.get_preferred_size()[1].height
        if not c["panel_top"]: y -= h
        win.move(scr.get_width() - 328, y)
        y = y + h + 8 if c["panel_top"] else y - 8

def close(n, timeout=False):
    if n not in cards: return False
    win, timer = cards.pop(n)
    if timer and not timeout: GLib.source_remove(timer)
    win.destroy(); arrange()
    return False

def show(replaces, ic, title, text, ms):
    n = replaces or last[0] + 1; last[0] = max(last[0], n)
    close(n)
    for old in list(cards)[:-3]: close(old)     # hoechstens vier gleichzeitig
    win = Gtk.Window(type=Gtk.WindowType.POPUP); win.set_size_request(320, -1); win.get_style_context().add_class("calendar")
    row = Gtk.Box(spacing=10, margin=12)
    img = icon(ic if ic and "/" not in ic else "dialog-information", 32); img.set_valign(Gtk.Align.START); row.add(img)
    col = Gtk.Box(orientation=1, spacing=3)
    for t, bold in ((title, True), (text, False)):
        if not t: continue
        l = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, max_width_chars=30, lines=4, ellipsize=3)
        l.set_markup("<b>%s</b>" % GLib.markup_escape_text(t) if bold else GLib.markup_escape_text(t)); col.add(l)
    row.pack_start(col, True, True, 0)
    ev = Gtk.EventBox(); ev.add(row); ev.connect("button-press-event", lambda *_: close(n)); win.add(ev)
    ms = 6000 if ms <= 0 else min(ms, 20000)
    cards[n] = (win, GLib.timeout_add(ms, close, n, True))
    win.show_all(); arrange()
    return n

def call(con, sender, path, iface, method, args, inv):
    if method == "Notify":
        _, replaces, ic, title, text, _, _, ms = args.unpack()
        inv.return_value(GLib.Variant("(u)", (show(replaces, ic, title, text, ms),)))
    elif method == "CloseNotification": close(args.unpack()[0]); inv.return_value(None)
    elif method == "GetCapabilities": inv.return_value(GLib.Variant("(as)", (["body"],)))
    else: inv.return_value(GLib.Variant("(ssss)", ("Bonbon", "Bonbon", "1.0", "1.2")))

def start():
    info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
    def got(con, name): con.register_object("/org/freedesktop/Notifications", info, call, None, None)
    Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.Notifications", Gio.BusNameOwnerFlags.NONE, got, None, None)
