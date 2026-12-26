"""Fenster als lebendige Karte auf dem Desktop: Eintrag aus der Leiste hochziehen"""
import cairo, math, time
from common import *
from i18n import tr
gi.require_version("GdkX11", "3.0")
from gi.repository import GdkX11
CW, CH, PAD = 260, 190, 16     # Kartengroesse und Rand fuer den Schein
cards = {}                     # xid -> Card
area = {"fixed": None}
busy = [False]                 # waehrend des Ziehens wird die Fensterliste nicht neu gebaut

def snapshot(w):
    if not w.is_minimized():
        try:
            g = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), w.get_xid())
            p = Gdk.pixbuf_get_from_window(g, 0, 0, g.get_width(), g.get_height())
            if p:
                f = min((CW - 16) / p.get_width(), (CH - 44) / p.get_height())
                return p.scale_simple(max(1, int(p.get_width() * f)), max(1, int(p.get_height() * f)), GdkPixbuf.InterpType.BILINEAR)
        except (TypeError, GLib.Error): pass
    return w.get_icon()

def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        cr.arc(cx, cy, r, a * math.pi / 2, (a + 1) * math.pi / 2)
    cr.close_path()
def paint(cr, pix, title, scale=1.0, glow=0.0, alpha=1.0, close=False):
    """Karte zeichnen, um ihre Mitte skaliert"""
    cr.save(); cr.translate(PAD + CW / 2, PAD + CH / 2); cr.scale(scale, scale); cr.translate(-CW / 2, -CH / 2)
    cr.push_group()
    for i in range(10, 0, -1):     # weicher Schatten, beim Leuchten in Pink
        rounded(cr, -i, -i + 4 * (1 - glow), CW + 2 * i, CH + 2 * i, 18 + i)
        cr.set_source_rgba(0.91 * glow, 0.24 * glow, 0.55 * glow, 0.025 + 0.04 * glow); cr.fill()
    rounded(cr, 0, 0, CW, CH, 18); cr.set_source_rgba(0.13, 0.08, 0.13, 0.93); cr.fill_preserve()
    cr.set_source_rgba(1, 0.54, 0.76, 0.45 + 0.55 * glow); cr.set_line_width(2); cr.stroke()
    x, y = (CW - pix.get_width()) / 2, 36 + (CH - 44 - pix.get_height()) / 2
    cr.save(); rounded(cr, x, y, pix.get_width(), pix.get_height(), 8); cr.clip(); Gdk.cairo_set_source_pixbuf(cr, pix, x, y); cr.paint(); cr.restore()
    cr.select_font_face("Ubuntu"); cr.set_font_size(13); cr.set_source_rgb(1, 1, 1); cr.move_to(14, 23); cr.show_text(title if len(title) < 30 else title[:28] + "…")
    if close: cr.arc(CW - 18, 18, 9, 0, 6.3); cr.set_source_rgb(0.86, 0.25, 0.36); cr.fill(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.6)
    if close:
        for a, b in ((-3.5, 3.5), (3.5, -3.5)): cr.move_to(CW - 18 + a, 14.5); cr.line_to(CW - 18 + b, 21.5); cr.stroke()
    cr.pop_group_to_source(); cr.paint_with_alpha(alpha); cr.restore()
def animate(seconds, step, done=None):
    start = time.monotonic()
    def tick():
        t = min(1, (time.monotonic() - start) / seconds)
        if step(t) is False: return False
        if t >= 1 and done: done()
        return t < 1
    GLib.timeout_add(16, tick)
def back(t): return 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2     # federt leicht ueber das Ziel

class Card(Gtk.EventBox):
    def __init__(self, win, pix, x, y):
        super().__init__(); self.get_style_context().add_class("desklet")
        self.win, self.pix, self.x, self.y = win, pix, x, y
        self.scale, self.glow, self.target, self.drag, self.hover, self.leaving = 0.75, 1.0, 0.0, None, False, False
        self.d = Gtk.DrawingArea(); self.d.set_size_request(CW + 2 * PAD, CH + 2 * PAD); self.add(self.d)
        self.d.connect("draw", lambda _, cr: paint(cr, self.pix, self.win.get_name(), self.scale, self.glow, 1.0, self.hover))
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("button-press-event", self.press); self.connect("motion-notify-event", self.motion); self.connect("button-release-event", self.release)
        self.connect("enter-notify-event", lambda *_: self.over(True)); self.connect("leave-notify-event", lambda *_: self.over(False))
        self.state_id = win.connect("state-changed", lambda w, *_: w.is_minimized() or self.leave())   # ueber die Leiste geholt
    def show_in(self, fixed):
        fixed.put(self, self.x, self.y); self.show_all()
        def step(t):
            self.scale = 0.75 + 0.25 * back(t); self.glow = 1 - t; self.d.queue_draw()
        animate(0.45, step)
    def over(self, on):
        self.hover = on; a, s = self.glow, self.scale; b, z = (0.7, 1.05) if on else (0.0, 1.0)
        self.target = b
        def step(t):
            if self.target != b or self.leaving: return False
            self.glow = a + (b - a) * t; self.scale = s + (z - s) * t; self.d.queue_draw()
        animate(0.18, step)
    def press(self, _, e):
        if e.button == 1: self.drag = (e.x_root, e.y_root, self.x, self.y, False, e.x, e.y)
        return True
    def motion(self, _, e):
        if not self.drag: return True
        px, py, x, y, moved, ex, ey = self.drag
        if moved or abs(e.x_root - px) + abs(e.y_root - py) > 6:
            self.drag = (px, py, x, y, True, ex, ey)
            self.x, self.y = max(0, int(x + e.x_root - px)), max(0, int(y + e.y_root - py))
            area["fixed"].move(self, self.x, self.y)
        return True
    def release(self, _, e):
        d, self.drag = self.drag, None
        if not d or d[4]: return True
        if math.hypot(d[5] - (PAD + CW - 18), d[6] - (PAD + 18)) < 16: self.leave()       # Kreuz: nur Karte weg
        else: self.leave(lambda: self.win.activate(Gtk.get_current_event_time() or int(time.monotonic() * 1000) % 2**31), grow=True)
        return True
    def leave(self, then=None, grow=False):
        if self.leaving: return
        self.leaving = True; cards.pop(self.win.get_xid(), None); self.win.disconnect(self.state_id)
        def step(t):
            self.scale = 1 + 0.08 * t if grow else 1 - 0.3 * t; self.glow = 1.0 if grow else self.glow; self.set_opacity(1 - t); self.d.queue_draw()
        def done():
            self.destroy()
            if then: then()
        animate(0.22, step, done)

def attach(fixed):
    """Nach jedem Neuaufbau des Desktops die Karten wieder einsetzen"""
    area["fixed"] = fixed
    for xid, old in list(cards.items()):
        win = old.win; win.disconnect(old.state_id)
        cards[xid] = Card(win, old.pix, old.x, old.y); cards[xid].show_in(fixed)
def forget(screen, win):
    c = cards.get(win.get_xid())
    if c: c.leave()

def draggable(button, w, on_panel, done):
    """button: Eintrag in der Leiste. on_panel(x, y) sagt, ob der Zeiger noch ueber der Leiste ist"""
    state = {}
    def press(_, e):
        if e.button == 1: state.update(at=(e.x_root, e.y_root), ghost=None); busy[0] = True
        return False
    def motion(_, e):
        if "at" not in state: return False
        if not state["ghost"]:
            if abs(e.x_root - state["at"][0]) + abs(e.y_root - state["at"][1]) < 14: return False
            pix = snapshot(w); g = Gtk.Window(type=Gtk.WindowType.POPUP); v = g.get_screen().get_rgba_visual()
            if v: g.set_visual(v)
            g.set_app_paintable(True); g.set_default_size(CW + 2 * PAD, CH + 2 * PAD)
            d = Gtk.DrawingArea(); g.add(d); live = {"scale": 0.2, "glow": 0.8, "alpha": 0.92}
            def draw(_, cr):
                cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
                paint(cr, pix, w.get_name(), live["scale"], live["glow"], live["alpha"])
            d.connect("draw", draw); state.update(ghost=g, pix=pix, live=live, area=d)
            def step(t):
                if state.get("ghost") is not g: return False
                live["scale"] = 0.2 + 0.8 * back(t); d.queue_draw()
            animate(0.3, step)
            g.move(int(e.x_root - CW / 2 - PAD), int(e.y_root - CH / 2 - PAD)); g.show_all()
        state["ghost"].move(int(e.x_root - CW / 2 - PAD), int(e.y_root - CH / 2 - PAD))
        state["live"]["alpha"] = 0.45 if on_panel(e.x_root, e.y_root) else 0.95; state["area"].queue_draw()
        return True
    def release(_, e):
        g = state.get("ghost"); state.pop("at", None); busy[0] = False
        if not g: return False
        state["ghost"] = None; g.destroy()
        if not on_panel(e.x_root, e.y_root) and area["fixed"]:
            s = Gdk.Screen.get_default(); xid = w.get_xid()
            x = max(0, min(int(e.x_root - CW / 2 - PAD), s.get_width() - CW - 2 * PAD)); y = max(0, min(int(e.y_root - CH / 2 - PAD), s.get_height() - CH - 2 * PAD))
            if xid in cards: cards[xid].leave()
            cards[xid] = Card(w, state["pix"], x, y); cards[xid].show_in(area["fixed"]); w.minimize()
        button.unset_state_flags(Gtk.StateFlags.ACTIVE | Gtk.StateFlags.PRELIGHT); GLib.idle_add(done)
        return True     # kein Klick ausloesen
    button.add_events(Gdk.EventMask.BUTTON_MOTION_MASK)
    button.connect("button-press-event", press); button.connect("motion-notify-event", motion); button.connect("button-release-event", release)
