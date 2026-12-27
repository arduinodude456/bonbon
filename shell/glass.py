"""Liquid Glass: rahmenloses Fenster mit weichgezeichnetem, halbdurchsichtigem Hintergrund"""
import cairo, math
from common import *

R = 28   # Eckenradius
CSS = """
window.glass, .glass viewport, .glass scrolledwindow, .glass stack, .glass flowbox, .glass flowboxchild { background: transparent; color: white; }
.glass button, .glass button image { color: white; }
.glass button, .glass switch, .glass switch slider, .glass entry { transition: none; }
.glass label { color: white; text-shadow: 0 1px 3px rgba(0,0,0,0.55); }
.glass .heading { font-size: 15pt; font-weight: bold; text-shadow: 0 0 12px #ff5fae; }
.glass separator { background: rgba(255,255,255,0.18); }
.glass .card { background: linear-gradient(160deg, rgba(255,255,255,0.15), rgba(255,255,255,0.05)); border: 1px solid rgba(255,255,255,0.24); border-radius: 20px; box-shadow: inset 0 1px rgba(255,255,255,0.28); }
.glass button { background: linear-gradient(rgba(255,255,255,0.24), rgba(255,255,255,0.07)); color: white; border: 1px solid rgba(255,255,255,0.34); border-radius: 18px; margin: 0;
  box-shadow: inset 0 1px rgba(255,255,255,0.45), inset 0 0 7px alpha(#ff5fae, 0.45); }
.glass button:hover { background: linear-gradient(alpha(#ff8ac1, 0.55), alpha(#e83e8c, 0.28)); border-color: #ffb3d6; box-shadow: inset 0 1px rgba(255,255,255,0.6), inset 0 0 16px #ff5fae; }
.glass button:active, .glass button:checked { background: alpha(#e83e8c, 0.65); box-shadow: inset 0 0 22px #ff8ac1; }
.glass button.category { background: transparent; border-color: transparent; box-shadow: none; }
.glass button.category:hover { background: rgba(255,255,255,0.14); border-color: rgba(255,255,255,0.4); box-shadow: inset 0 0 22px alpha(#ff5fae, 0.95); }
.glass button.category:hover image { -gtk-icon-shadow: 0 0 10px white; }
.glass button.close { border-radius: 18px; min-width: 24px; min-height: 24px; padding: 4px; }
.glass entry { background: rgba(10,0,20,0.32); color: white; border: 1px solid rgba(255,255,255,0.32); caret-color: #ff8ac1; box-shadow: inset 0 1px 4px rgba(0,0,0,0.35); }
.glass entry:focus { border-color: #ff8ac1; box-shadow: 0 0 14px #ff5fae; }
.glass entry image { color: white; }
.glass combobox button { background: rgba(10,0,20,0.32); }
.glass combobox button label, .glass combobox cellview { color: white; }
.glass switch { background-color: rgba(10,0,20,0.4); background-image: none; border: 1px solid rgba(255,255,255,0.38); }
.glass switch:checked { background-image: linear-gradient(#ff77b4, #e83e8c); border-color: #ffc2de; box-shadow: inset 0 0 8px white; }
.glass scale trough, .glass progressbar trough { background: rgba(255,255,255,0.16); }
.glass scale highlight { background: #ff5fae; }
.glass scale value { color: white; }
.glass scrollbar slider { background: rgba(255,255,255,0.35); }
.glass menu, .glass menu menuitem label { text-shadow: none; }
.glass menu label, .glass menu cellview { color: #33202c; }
.glass menu menuitem:hover label, .glass menu menuitem:hover cellview { color: white; }
"""
_provider = []
def style():
    """Glas-Stil in der aktuellen Farbpalette anwenden"""
    screen = Gdk.Screen.get_default()
    for old in _provider: Gtk.StyleContext.remove_provider_for_screen(screen, old)
    _provider[:] = [Gtk.CssProvider()]; _provider[0].load_from_data(recolor(CSS, load()["palette"]).encode())
    Gtk.StyleContext.add_provider_for_screen(screen, _provider[0], 900)

def snapshot():
    """Bildschirm fotografieren und weichzeichnen (muss vor dem Anzeigen passieren)"""
    s = Gdk.Screen.get_default(); W, H = s.get_width(), s.get_height()
    pix = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), 0, 0, W, H)
    if not pix: return None
    # schrittweise halbieren und wieder verdoppeln: weich und ohne Kloetzchen
    sizes = [(W // f, H // f) for f in (2, 4, 8, 16)]
    for w, h in sizes + sizes[-2::-1] + [(W, H)]: pix = pix.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
    return pix

def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -0.5), (x + w - r, y + h - r, 0), (x + r, y + h - r, 0.5), (x + r, y + r, 1)):
        cr.arc(cx, cy, r, a * math.pi, (a + 0.5) * math.pi)
    cr.close_path()

class Glass(Gtk.Window):
    def __init__(self, title, w, h):
        super().__init__(title=title)
        self.blur = snapshot()
        s = Gdk.Screen.get_default(); w = min(w, s.get_width() - 40); h = min(h, s.get_height() - load()["panel_size"] - 24)
        visual = s.get_rgba_visual()
        if visual: self.set_visual(visual)
        self.set_app_paintable(True); self.set_decorated(False); self.set_wmclass("bonbon-glass", "Bonbon-glass")
        self.set_default_size(w, h); self.set_position(Gtk.WindowPosition.CENTER); self.get_style_context().add_class("glass")
        self.origin = ((s.get_width() - w) // 2, (s.get_height() - h) // 2); self.grabbed = None
        self.connect("draw", self.paint_glass); self.connect("configure-event", self.moved); self.connect("destroy", Gtk.main_quit)
        # eigene Kopfzeile: zum Verschieben ziehen, Kreuz zum Schliessen
        self.header = Gtk.EventBox(visible_window=False)
        row = Gtk.Box(spacing=8, margin_top=12, margin_start=20, margin_end=14); self.header.add(row)
        self.heading = Gtk.Label(label=title, xalign=0); self.heading.get_style_context().add_class("heading"); row.pack_start(self.heading, True, True, 0)
        for ic, tip, cb, cls in (("window-minimize-symbolic", "Minimieren", self.iconify, "close"), ("window-close-symbolic", "Schließen", self.destroy, "close")):
            b = button("", ic, cb, 16); b.get_style_context().add_class(cls); b.set_tooltip_text(tip); row.pack_start(b, False, False, 0)
        self.header.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        self.header.connect("button-press-event", lambda _, e: setattr(self, "grabbed", (e.x_root - self.origin[0], e.y_root - self.origin[1])) if e.button == 1 else None)
        self.header.connect("button-release-event", lambda *_: setattr(self, "grabbed", None))
        self.header.connect("motion-notify-event", lambda _, e: self.grabbed and self.move(int(e.x_root - self.grabbed[0]), int(e.y_root - self.grabbed[1])))
    def moved(self, *_):
        o = self.get_window().get_origin(); self.origin = (o[1], o[2]); self.queue_draw(); return False
    def paint_glass(self, _, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.save(); rounded(cr, 0, 0, w, h, R); cr.clip()
        if self.blur:
            Gdk.cairo_set_source_pixbuf(cr, self.blur, -self.origin[0], -self.origin[1]); cr.paint()
        cr.set_source_rgba(0.11, 0.04, 0.16, 0.62 if self.blur else 0.88); cr.paint()
        rgb = [int(recolor("#e83e8c", load()["palette"])[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        for x, y, r, c in ((w * 0.1, 0, w * 0.55, (1, 1, 1)), (w, h, w * 0.6, rgb), (0, h, w * 0.4, (0.45, 0.35, 1.0))):   # Lichtflecken
            g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *c, 0.22); g.add_color_stop_rgba(1, *c, 0); cr.set_source(g); cr.paint()
        cr.restore()
        # Glaskante: oben links hell, unten rechts in der Akzentfarbe
        g = cairo.LinearGradient(0, 0, w, h)
        for stop, c, a in ((0, (1, 1, 1), 0.85), (0.35, (1, 1, 1), 0.18), (0.65, (1, 1, 1), 0.12), (1, rgb, 0.95)): g.add_color_stop_rgba(stop, *c, a)
        rounded(cr, 0.75, 0.75, w - 1.5, h - 1.5, R - 0.75); cr.set_source(g); cr.set_line_width(1.5); cr.stroke()
        return False

def redraw_all(win):
    """Bei Mauswechseln und Scrollen das ganze Glas neu zeichnen, damit keine Reste stehen bleiben"""
    def walk(w):
        if isinstance(w, (Gtk.Button, Gtk.Switch)): w.connect("state-flags-changed", lambda *_: win.queue_draw())
        if isinstance(w, Gtk.ScrolledWindow): w.get_vadjustment().connect("value-changed", lambda *_: win.queue_draw())
        if isinstance(w, Gtk.Container): w.forall(walk)
    walk(win)

def window(title, w, h):
    theme(); style(); return Glass(title, w, h)
