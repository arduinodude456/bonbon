"""Benachrichtigungen (org.freedesktop.Notifications)
Neue blenden oben ein wie bei Android. Die Glocke in der Leiste laesst alle einzeln von links hereinschweben.
Anklicken oeffnet, zur Seite wischen loescht, das Mausrad scrollt."""
import cairo, time
from common import *

XML = """<node><interface name="org.freedesktop.Notifications">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
</interface></node>"""
STYLE = """
window.notes { background:transparent; }
.note { background:#fbf4f8; border:2px solid #f3c4da; border-radius:20px; padding:10px 14px; }
.note label { color:#33202c; }
"""
W = 340          # Breite einer Karte
items = {}       # Nummer -> Eintrag, neueste zuletzt
last = [0]; bus = [None]; banners = {}; center = {"win": None}; bells = []

def signal_(name, fmt, *values):
    if bus[0]: bus[0].emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications", name, GLib.Variant(fmt, values))

def animate(widget, seconds, step, done=None):
    """step(0..1) etwa 60-mal pro Sekunde; bricht ab, wenn das Widget weg ist"""
    start = time.monotonic(); alive = [True]
    handler = widget.connect("destroy", lambda *_: alive.__setitem__(0, False))
    def tick():
        if not alive[0]: return False
        t = min(1, (time.monotonic() - start) / seconds); step(t)
        if t < 1: return True
        widget.disconnect(handler)
        if done: done()
        return False
    GLib.timeout_add(16, tick)

def out_back(t): return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2   # schwingt leicht ueber
def out(t): return 1 - (1 - t) ** 3

def transparent(win):
    visual = win.get_screen().get_rgba_visual()
    if visual: win.set_visual(visual)
    win.set_app_paintable(True); win.get_style_context().add_class("notes")
    def clear(_, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER); return False
    win.connect("draw", clear)

def card(e, click, drag, dropped):
    """Karte mit Klick und Wischen. drag(dx) bewegt sie, dropped(dx) entscheidet ueber das Loslassen"""
    row = Gtk.Box(spacing=10); row.get_style_context().add_class("note")
    img = icon(e["icon"] if e["icon"] and "/" not in e["icon"] else "dialog-information", 32); img.set_valign(Gtk.Align.START); row.add(img)
    col = Gtk.Box(orientation=1, spacing=2); labels = []
    for text, bold in ((e["title"], True), (e["text"], False), (e["time"], False)):
        if not text: continue
        l = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, max_width_chars=28, lines=3, ellipsize=3)
        esc = GLib.markup_escape_text(text)
        l.set_markup("<b>%s</b>" % esc if bold else "<small>%s</small>" % esc if text == e["time"] else esc)
        col.add(l); labels.append(l)
    row.pack_start(col, True, True, 0)
    ev = Gtk.EventBox(visible_window=False); ev.add(row); ev.set_size_request(W, -1)
    ev.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
    state = {"x": None, "moved": False}
    def press(_, v):
        if v.button == 1: state.update(x=v.x_root, moved=False)
        return True
    def motion(_, v):
        if state["x"] is None: return True
        dx = v.x_root - state["x"]
        if abs(dx) > 8: state["moved"] = True
        if state["moved"]: drag(dx)
        return True
    def release(_, v):
        if state["x"] is None: return True
        dx = v.x_root - state["x"]; state["x"] = None
        if state["moved"]: dropped(dx)
        else: click(labels)
        return True
    ev.connect("button-press-event", press); ev.connect("motion-notify-event", motion); ev.connect("button-release-event", release)
    return ev

def activate(n, labels):
    """Klick: Aktion des Programms, sonst den ganzen Text aufklappen"""
    e = items.get(n)
    if not e: return False
    if e["default"]: signal_("ActionInvoked", "(us)", n, "default")
    elif e["icon"] == "system-software-update": app("updates")
    else:
        for l in labels: l.set_lines(-1); l.set_ellipsize(0)
        return False
    remove(n); return True

def badge():
    unread = sum(not e["read"] for e in items.values())
    for label in bells: label.set_text(str(unread) if unread else "")

def bell():
    """Glocke fuer die Leiste"""
    bells.clear(); b = Gtk.Button(); box = Gtk.Box(spacing=4)
    box.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(os.path.join(BASE, "assets", "bell.svg"), 20, 20))); number = Gtk.Label(); box.add(number); b.add(box)
    b.set_tooltip_text("Benachrichtigungen"); b.connect("clicked", lambda *_: toggle()); bells.append(number); badge()
    return b

def remove(n, reason=2):
    if items.pop(n, None) is None: return
    hide_banner(n); signal_("NotificationClosed", "(uu)", n, reason); badge()

# ---- Einblenden von oben ----
def hide_banner(n, dx=0):
    b = banners.pop(n, None)
    if not b: return False
    win, timer, x, y = b
    if timer: GLib.source_remove(timer)
    h = win.get_allocated_height()
    if dx: step = lambda t: (win.move(int(x + dx + (W if dx > 0 else -W) * out(t)), y), win.set_opacity(1 - t))
    else: step = lambda t: (win.move(x, int(y - (h + y) * t * t)), win.set_opacity(1 - t))
    animate(win, 0.25, step, win.destroy)
    return False

def timeout(n):
    if n in banners: banners[n][1] = 0
    return hide_banner(n)

def banner(n, ms):
    for old in list(banners): hide_banner(old)
    win = Gtk.Window(type=Gtk.WindowType.POPUP); transparent(win)
    c = load(); x = (win.get_screen().get_width() - W) // 2; y = (c["panel_size"] if c["panel_top"] else 0) + 10
    def click(labels):
        if activate(n, labels): return
        b = banners.get(n)
        if b and b[1]: GLib.source_remove(b[1]); b[1] = 0   # aufgeklappt: bleibt stehen
    def dropped(dx):
        if abs(dx) > 90: hide_banner(n, dx)   # nur ausblenden, in der Zentrale bleibt sie
        else: win.move(x, y); win.set_opacity(1)
    win.add(card(items[n], click, lambda dx: (win.move(int(x + dx), y), win.set_opacity(max(0.3, 1 - abs(dx) / W))), dropped))
    win.move(x, -200); win.show_all(); h = win.get_preferred_size()[1].height
    banners[n] = [win, GLib.timeout_add(ms, timeout, n), x, y]
    animate(win, 0.35, lambda t: win.move(x, int(-h + (y + h) * out_back(t))))

# ---- Zentrale: Karten schweben von links herein ----
def close_center():
    if center["win"]: center["win"].destroy(); center["win"] = None

def toggle():
    if center["win"]: return close_center()
    for n in list(banners): hide_banner(n)
    for e in items.values(): e["read"] = True
    badge()
    win = Gtk.Window(type=Gtk.WindowType.POPUP); transparent(win); center["win"] = win
    screen = win.get_screen(); c = load(); P = c["panel_size"]; H = screen.get_height() - P
    win.set_size_request(W + 60, H); win.move(0, P if c["panel_top"] else 0)
    scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    fixed = Gtk.Fixed(); scroll.add(fixed); win.add(scroll)
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    win.connect("button-press-event", lambda *_: close_center() or True)   # Klick ins Leere schliesst
    cards = []   # [Nummer, Widget, y]
    def layout():
        y = 10
        for entry in cards:
            h = entry[1].get_preferred_height_for_width(W)[1]; old = entry[2]; entry[2] = y
            if old is not None and old != y:
                animate(entry[1], 0.25, lambda t, w=entry[1], a=old, b=y: fixed.move(w, 12, int(a + (b - a) * out(t))))
            y += h + 10
        fixed.set_size_request(W + 40, y)
    def add(n):
        entry = [n, None, None]
        def drag(dx): fixed.move(w, int(12 + dx), entry[2]); w.set_opacity(max(0.2, 1 - abs(dx) / W))
        def gone():
            cards.remove(entry); w.destroy(); remove(n)
            if not cards: close_center()
            else: layout()
        def dropped(dx):
            if abs(dx) <= 90: fixed.move(w, 12, entry[2]); w.set_opacity(1); return
            end = W + 80 if dx > 0 else -W - 40
            animate(w, 0.2, lambda t: (fixed.move(w, int(12 + dx + (end - dx) * out(t)), entry[2]), w.set_opacity(1 - t)), gone)
        def click(labels):
            if activate(n, labels): close_center()
            else: GLib.idle_add(lambda: layout() and False)
        w = card(items[n], click, drag, dropped); entry[1] = w; fixed.put(w, -W - 40, 0); w.show_all(); cards.append(entry)
    for n in reversed(list(items)): add(n)
    if not cards:
        empty = Gtk.Label(label="Keine Benachrichtigungen"); box = Gtk.EventBox(); box.add(empty); box.get_style_context().add_class("note")
        box.set_size_request(W, -1); fixed.put(box, -W - 40, 10); cards.append([0, box, None])
    win.show_all(); layout()
    for i, (n, w, y) in enumerate(cards):
        delay = min(i, 5) * 0.05; total = 0.5
        def step(t, w=w, y=y, delay=delay):   # nacheinander, alles zusammen in 0,5 s
            u = max(0, min(1, (t * total - delay) / (total - delay)))
            fixed.move(w, int(-W - 40 + (W + 52) * out_back(u)), y); w.set_opacity(min(1, u * 2))
        w.set_opacity(0); animate(w, total, step)

def show(replaces, ic, title, text, ms, actions=()):
    n = replaces or last[0] + 1; last[0] = max(last[0], n)
    items.pop(n, None); hide_banner(n)
    items[n] = {"icon": ic, "title": title, "text": text, "time": time.strftime("%H:%M"), "read": False, "default": "default" in actions[::2]}
    for old in list(items)[:-50]: remove(old, 4)
    close_center(); banner(n, 6000 if ms <= 0 else min(ms, 20000)); badge()
    return n

def call(con, sender, path, iface, method, args, inv):
    if method == "Notify":
        _, replaces, ic, title, text, actions, _, ms = args.unpack()
        inv.return_value(GLib.Variant("(u)", (show(replaces, ic, title, text, ms, actions),)))
    elif method == "CloseNotification": remove(args.unpack()[0], 3); close_center(); inv.return_value(None)
    elif method == "GetCapabilities": inv.return_value(GLib.Variant("(as)", (["body", "actions", "persistence"],)))
    else: inv.return_value(GLib.Variant("(ssss)", ("Bonbon", "Bonbon", "1.0", "1.2")))

def start():
    css = Gtk.CssProvider(); css.load_from_data(recolor(STYLE, load()["palette"]).encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 760)
    info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
    def got(con, name): bus[0] = con; con.register_object("/org/freedesktop/Notifications", info, call, None, None)
    Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.Notifications", Gio.BusNameOwnerFlags.NONE, got, None, None)
