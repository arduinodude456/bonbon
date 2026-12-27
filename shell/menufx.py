"""Effekte im Startmenue: Standard (ruhig), Cyber (Neon und Scanlines), Anime (Speedlines, Bluetenblaetter, Funkeln)"""
import cairo, math, random, time
from common import *

CSS = b"""
window.menu.fx-cyber { background: #060d1a; border: 1px solid #00e5ff; }
.menu.fx-cyber label { font-family: "Ubuntu Mono", monospace; color: #d6fbff; }
.menu.fx-cyber button { border-radius: 2px; border-left: 3px solid transparent; }
.menu.fx-cyber button:hover { background: rgba(0,229,255,0.16); border-left-color: #ff2bd6; box-shadow: 0 0 12px rgba(0,229,255,0.85), inset 0 0 10px rgba(0,229,255,0.4); }
.menu.fx-cyber button:hover label { text-shadow: -2px 0 #ff2bd6, 2px 0 #00e5ff; }
.menu.fx-cyber button.sel { background: rgba(255,43,214,0.18); border-left-color: #00e5ff; }
.menu.fx-cyber entry { background: #0b1830; border: 1px solid #00e5ff; border-radius: 2px; box-shadow: 0 0 10px rgba(0,229,255,0.6); caret-color: #ff2bd6; }
window.menu.fx-anime { background: linear-gradient(160deg, #2c1b52, #6d2a70 60%, #b8487e); border: 2px solid #ffd1ec; }
.menu.fx-anime label { color: white; font-weight: bold; text-shadow: 1px 1px 0 #3a1140; }
.menu.fx-anime button { border-radius: 18px; transition: all 160ms cubic-bezier(0.3,1.8,0.5,1); }
.menu.fx-anime button:hover { background: rgba(255,255,255,0.22); box-shadow: 0 0 14px #ffc4e8, inset 0 0 0 2px white; padding-left: 14px; }
.menu.fx-anime button.sel { background: rgba(255,255,255,0.2); border-left: 4px solid #ffe36e; }
.menu.fx-anime entry { background: rgba(255,255,255,0.18); border: 2px solid white; border-radius: 18px; }
"""
FPS = 30

class Fx:
    def __init__(self, menu, content):
        self.menu = menu; self.kind = "standard"; self.timer = None; self.began = 0.0; self.petals = []; self.stars = []; self.home = None
        p = Gtk.CssProvider(); p.load_from_data(CSS); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 850)
        self.area = Gtk.DrawingArea(); self.area.connect("draw", self.draw)
        over = Gtk.Overlay(); over.add(content); over.add_overlay(self.area); over.set_overlay_pass_through(self.area, True); menu.add(over)
        menu.connect("hide", lambda *_: self.stop())
    def prepare(self, kind):
        """vor dem Anzeigen: Stil waehlen"""
        self.stop(); self.kind = kind
        c = self.menu.get_style_context()
        for k in ("cyber", "anime"): (c.add_class if k == kind else c.remove_class)("fx-" + k)
    def start(self):
        if self.kind not in ("cyber", "anime"): return
        self.began = time.monotonic(); self.home = self.menu.get_position()
        w, h = self.menu.get_size()
        self.petals = [[random.uniform(0, w), random.uniform(-h * 0.3, h), random.uniform(24, 55), random.uniform(5, 9), random.uniform(0, 6.3)] for _ in range(18)]
        self.stars = [[random.uniform(12, w - 12), random.uniform(12, h - 12), random.uniform(0, 6.3), random.uniform(4, 9)] for _ in range(11)]
        self.timer = GLib.timeout_add(1000 // FPS, self.tick)
    def stop(self):
        if self.timer: GLib.source_remove(self.timer); self.timer = None
    def tick(self):
        t = time.monotonic() - self.began
        if self.kind == "anime":
            h = self.menu.get_size()[1]; x, y = self.home
            # federnd hereinschwingen
            off = 60 * math.exp(-t * 9) * math.cos(t * 17) if t < 0.6 else 0
            self.menu.move(x, int(y + (off if not load()["panel_top"] else -off)))
            for p in self.petals:
                p[1] += p[2] / FPS; p[0] += math.sin(t * 1.4 + p[4]) * 0.7
                if p[1] > h + 10: p[1] = -10
        self.area.queue_draw(); return True
    def draw(self, area, cr):
        if not self.timer: return False
        w, h = area.get_allocated_width(), area.get_allocated_height(); t = time.monotonic() - self.began
        (self.cyber if self.kind == "cyber" else self.anime)(cr, w, h, t); return False
    def cyber(self, cr, w, h, t):
        cr.set_source_rgba(0, 0.9, 1, 0.045)
        for y in range(0, h, 4): cr.rectangle(0, y, w, 1)
        cr.fill()
        y = (t * 110) % (h + 160) - 80                       # wandernder Lichtbalken
        g = cairo.LinearGradient(0, y - 40, 0, y); g.add_color_stop_rgba(0, 0, 0.9, 1, 0); g.add_color_stop_rgba(1, 0, 0.9, 1, 0.13)
        cr.set_source(g); cr.rectangle(0, y - 40, w, 40); cr.fill()
        for x0, y0, dx, dy in ((3, 3, 1, 1), (w - 3, 3, -1, 1), (3, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):   # Eckwinkel
            for width, a in ((7, 0.2), (2, 1.0)):
                cr.set_line_width(width); cr.set_source_rgba(1, 0.17, 0.84, a)
                cr.move_to(x0 + 26 * dx, y0); cr.line_to(x0, y0); cr.line_to(x0, y0 + 26 * dy); cr.stroke()
        pos = (t * 260) % (2 * w)                              # Datenimpuls am oberen Rand
        cr.set_source_rgba(0, 0.9, 1, 0.9); cr.rectangle(pos - 60, 0, 60, 2); cr.rectangle(w - pos, h - 2, 60, 2); cr.fill()
        if t < 0.45:                                           # Aufbau von oben nach unten mit Stoerbildern
            edge = h * (t / 0.45)
            cr.set_source_rgba(0.02, 0.05, 0.1, 0.96); cr.rectangle(0, edge, w, h - edge); cr.fill()
            cr.set_source_rgba(0, 0.9, 1, 0.95); cr.rectangle(0, edge - 2, w, 3); cr.fill()
            for _ in range(7):
                cr.set_source_rgba(*random.choice(((0, 0.9, 1), (1, 0.17, 0.84))), 0.55)
                cr.rectangle(random.uniform(-40, w), random.uniform(0, h), random.uniform(30, 200), random.uniform(2, 7)); cr.fill()
    def anime(self, cr, w, h, t):
        for x, y, speed, size, ph in self.petals:              # Kirschbluetenblaetter
            cr.save(); cr.translate(x, y); cr.rotate(t * 1.3 + ph); cr.scale(1, 0.55 + 0.25 * math.sin(t * 2 + ph))
            cr.move_to(-size, 0); cr.curve_to(-size / 2, -size, size / 2, -size, size, -size * 0.25); cr.line_to(size * 0.65, 0); cr.line_to(size, size * 0.25)
            cr.curve_to(size / 2, size, -size / 2, size, -size, 0); cr.set_source_rgba(1, 0.74, 0.87, 0.6); cr.fill(); cr.restore()
        for x, y, ph, size in self.stars:                      # vierzackiges Funkeln
            s = size * max(0, math.sin(t * 2.2 + ph)) ** 3
            if s < 0.5: continue
            cr.move_to(x, y - s)
            for ex, ey in ((x + s, y), (x, y + s), (x - s, y), (x, y - s)): cr.curve_to(x, y, x, y, ex, ey)
            cr.set_source_rgba(1, 0.97, 0.75, 0.95); cr.fill()
        if t < 0.5:                                            # Speedlines vom Menueknopf aus
            a = 1 - t / 0.5; cx, cy = 30, 0 if load()["panel_top"] else h; rnd = random.Random(int(t * 24))
            for _ in range(60):
                ang = rnd.uniform(0, 6.3); inner = rnd.uniform(90, 260) + t * 500; far = w + h; half = rnd.uniform(0.004, 0.018)
                cr.move_to(cx + inner * math.cos(ang), cy + inner * math.sin(ang))
                for d in (-half, half): cr.line_to(cx + far * math.cos(ang + d), cy + far * math.sin(ang + d))
                cr.close_path()
            cr.set_source_rgba(1, 1, 1, 0.75 * a); cr.fill()
