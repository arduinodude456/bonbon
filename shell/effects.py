#!/usr/bin/env python3
"""Wettereffekte als durchklickbares Overlay: Schnee, Regen, Herbstlaub, Seifenblasen"""
import cairo, math, random, time, signal
from common import *
gi.require_version("Wnck", "3.0")
from gi.repository import Wnck
TH, B = 32, 4          # Titelleiste und Rand wie in bonbonwm
STEP = 4               # Breite einer Schneesaeule
MAXH = 42              # hoechster Schnee auf Titelleisten
FLOORH = 64            # hoechste Verwehung unten
WHITE = (0.915, 0.915, 0.905)
FPS = 25

class Surface:
    """Flaeche, auf der etwas liegen bleibt: Titelleiste oder Leiste"""
    def __init__(self, x, y, w):
        self.x, self.y, self.h, self.visible = x, y, [0.0] * max(1, w // STEP), []
        self.max = MAXH
        a, b = random.uniform(0, 6), random.uniform(0, 6)       # Verwehungen: nicht ueberall gleich viel
        self.drift = lambda i, a=a, b=b: 1 + 0.45 * math.sin(i / 17 + a) + 0.3 * math.sin(i / 6.5 + b)
    def col(self, x):
        i = int((x - self.x) // STEP)
        return i if 0 <= i < len(self.h) and self.visible[i] else None

class Effects(Gtk.Window):
    def __init__(self, kind):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.kind = kind; s = Gdk.Screen.get_default(); self.W, self.H = s.get_width(), s.get_height()
        visual = s.get_rgba_visual()
        if not visual: raise SystemExit("Effekte brauchen den Compositor (picom)")
        self.set_visual(visual); self.set_app_paintable(True); self.set_default_size(self.W, self.H); self.move(0, 0)
        self.wnck = Wnck.Screen.get_default(); self.surfaces = {}; self.parts = []; self.balls = []; self.men = []; self.splash = []
        self.mouse = (0, 0); self.mv = (0, 0); self.held = None; self.old = cairo.Region(); self.last_scan = 0; self.hidden = False
        self.connect("draw", self.draw); self.show_all()
        self.input_shape_combine_region(cairo.Region())     # Klicks gehen an die Fenster darunter
        GLib.timeout_add(1000 // FPS, self.tick)

    # ---- Flaechen ----
    def scan(self):
        self.wnck.force_update(); c = load(); P = c["panel_size"]
        floor = self.H if c["panel_top"] else self.H - P
        wins = []; self.hidden = False
        for w in self.wnck.get_windows_stacked():
            if w.is_minimized() or w.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK): continue
            x, y, ww, wh = w.get_client_window_geometry()
            if w.is_fullscreen(): self.hidden = True
            if w.get_class_group_name() == "Bonbon-glass": wins.append((w.get_xid(), x, y, ww, wh))   # ohne Rahmen
            else: wins.append((w.get_xid(), x - B, y - TH, ww + 2 * B, wh + TH + B))
        seen = {"floor"}
        f = self.surfaces.get("floor") or Surface(0, floor, self.W); f.y = floor; f.max = FLOORH; self.surfaces["floor"] = f
        for n, (xid, x, y, w, h) in enumerate(wins):
            seen.add(xid); old = self.surfaces.get(xid)
            if not old: old = self.surfaces[xid] = Surface(x, y, w)
            dx, dy = x - old.x, y - old.y
            if abs(dx) + abs(dy) > 10: self.shake(old, dx, dy)     # geschuettelt: Schnee fliegt weg
            old.x, old.y = x, y
            n_cols = max(1, w // STEP); old.h = (old.h + [0.0] * n_cols)[:n_cols]
        for key in list(self.surfaces):
            if key not in seen: self.shake(self.surfaces.pop(key), 0, 0, 1.0)
        for key, s in self.surfaces.items():                        # verdeckte Teile zaehlen nicht
            above = wins if key == "floor" else wins[[w[0] for w in wins].index(key) + 1:]
            s.visible = [not any(x <= s.x + i * STEP < x + w and y < s.y - 1 < y + h for _, x, y, w, h in above) and s.y > 20 for i in range(len(s.h))]
    def shake(self, s, dx, dy, part=None):
        part = part or min(0.9, (abs(dx) + abs(dy)) / 60)
        for i, h in enumerate(s.h):
            if h > 1 and random.random() < part:
                s.h[i] = h * (1 - part)
                if len(self.parts) < 700:
                    self.parts.append(self.new(s.x + i * STEP, s.y - h, -dx * 4 + random.uniform(-60, 60), -dy * 3 - random.uniform(20, 140)))

    # ---- Teilchen ----
    def new(self, x=None, y=None, vx=0, vy=0):
        k = self.kind; x = random.uniform(0, self.W) if x is None else x
        if y is None: y = self.H + 10 if k == "bubbles" else -10
        size = {"snow": random.uniform(0.8, 2.4), "rain": random.uniform(9, 18), "leaves": random.uniform(6, 11), "bubbles": random.uniform(8, 24)}[k]
        return [x, y, vx, vy, size, random.uniform(0, 6.3), random.choice(((0.91, 0.45, 0.1), (0.8, 0.2, 0.1), (0.95, 0.72, 0.1), (0.55, 0.35, 0.1)))]
    def spawn(self):
        rate, most = {"snow": (3, 450), "rain": (9, 260), "leaves": (0.25, 40), "bubbles": (0.2, 25)}[self.kind]
        n = int(rate) + (random.random() < rate % 1)
        for _ in range(n):
            if len(self.parts) < most: self.parts.append(self.new())
    def settle(self, s, i, amount):
        for j, a in ((i - 1, 0.25), (i, 0.5), (i + 1, 0.25)):
            if 0 <= j < len(s.h) and s.visible[j]: s.h[j] = min(s.max * min(1, 0.6 * s.drift(j)), s.h[j] + amount * a * s.drift(j))
    def step(self, dt, t):
        mx, my = self.mouse; keep = []; k = self.kind
        for p in self.parts:
            x, y, vx, vy, size, ph, color = p
            if k == "snow": vx += (math.sin(t * 1.5 + ph) * 18 - vx) * dt * 1.5; vy += (55 + size * 12 - vy) * dt * 2
            elif k == "rain": vx += (90 - vx) * dt; vy = min(900, vy + 1800 * dt)
            elif k == "leaves": vx += (math.sin(t + ph) * 90 + 30 - vx) * dt; vy += (50 - vy) * dt * 2
            else: vx += (math.sin(t * 2 + ph) * 30 - vx) * dt; vy += (-45 - vy) * dt
            dx, dy = x - mx, y - my; d = math.hypot(dx, dy) or 1
            if k == "rain" and abs(dx) < 70 and -60 < dy < 0:      # Mauszeiger ist ein Regenschirm
                self.drops(x, y, 2); continue
            if d < 50:
                if k == "bubbles": self.drops(x, y, 6); continue    # zerplatzt
                vx += (dx / d * 500 + self.mv[0] * 3) * dt * 4; vy += (dy / d * 400) * dt * 4
            nx, ny = x + vx * dt, y + vy * dt; landed = False
            if vy > 0 and k != "bubbles":
                for s in self.surfaces.values():
                    i = s.col(nx)
                    if i is not None and y <= s.y - s.h[i] < ny + 1:
                        if k == "snow": self.settle(s, i, size * 3.2)
                        elif k == "rain": self.drops(nx, s.y, 3)
                        else: s.h[i] = min(9, s.h[i] + 3)
                        landed = True; break
            if not landed and -40 < nx < self.W + 40 and -200 < ny < self.H + 40:
                p[0], p[1], p[2], p[3] = nx, ny, vx, vy; keep.append(p)
        self.parts = keep
        for d in self.splash: d[0] += d[2] * dt; d[1] += d[3] * dt; d[3] += 900 * dt; d[4] -= dt
        self.splash = [d for d in self.splash if d[4] > 0]
    def drops(self, x, y, n):
        for _ in range(n):
            if len(self.splash) < 150: self.splash.append([x, y, random.uniform(-80, 80), -random.uniform(40, 160), 0.35])

    def relax(self):
        """Steile Kanten rutschen nach, so bleibt die Decke weich"""
        for s in self.surfaces.values():
            h = s.h
            for i in range(len(h) - 1):
                d = h[i] - h[i + 1]
                move = d * 0.03 + (max(0, abs(d) - 3) * 0.25 * (1 if d > 0 else -1))
                h[i] -= move; h[i + 1] += move
    def blanket(self, cr, s):
        """Jedes sichtbare Stueck als eine geschlossene, runde Form"""
        n = len(s.h); i = 0
        while i < n:
            if not s.visible[i] or s.h[i] < 0.8: i += 1; continue
            j = i
            while j < n and s.visible[j] and s.h[j] >= 0.8: j += 1
            pts = []
            for k in range(i, j):
                part = s.h[max(i, k - 2):min(j, k + 3)]; v = sum(part) / len(part)
                edge = min(k - i + 0.5, j - k - 0.5) * STEP          # runde Enden
                if edge < 14: v *= math.sqrt(max(0.05, 1 - (1 - edge / 14) ** 2))
                pts.append((s.x + k * STEP + STEP / 2, s.y - v))
            x0, x1, base = s.x + i * STEP, s.x + j * STEP, s.y + 3
            cr.move_to(x0, base); cr.line_to(x0, pts[0][1])
            px, py = x0, pts[0][1]
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + [(x1, pts[-1][1])]):
                mx, my = (ax + bx) / 2, (ay + by) / 2
                cr.curve_to(px + (ax - px) * 2 / 3, py + (ay - py) * 2 / 3, mx + (ax - mx) * 2 / 3, my + (ay - my) * 2 / 3, mx, my); px, py = mx, my
            cr.line_to(x1, base)
            # unten leicht wellig, als haenge der Schnee ueber die Kante
            x = x1
            while x > x0:
                nx = max(x0, x - 36); cr.curve_to(x - 12, base + 2.5 * math.sin(x / 29), nx + 12, base + 2.5 * math.sin(nx / 41), nx, base); x = nx
            cr.close_path(); cr.set_source_rgb(*WHITE); cr.fill()
            i = j

    # ---- Schnee anfassen: wegschieben, Baelle, Schneemaenner ----
    def play(self, dt, ctrl):
        mx, my = self.mouse; speed = math.hypot(*self.mv)
        for s in self.surfaces.values():
            for i, h in enumerate(s.h):
                if h < 2 or not s.visible[i] or abs(s.x + i * STEP - mx) > 16 or not s.y - h - 14 < my < s.y + 6: continue
                if ctrl:                          # Strg gedrueckt: Schnee aufsammeln
                    r = self.held or 9; take = min(h, 120 * dt); s.h[i] -= take; self.held = min(26, r + take * 0.35)
                elif speed > 40:                  # wegschieben
                    move = h * 0.7; s.h[i] -= move; j = i + (4 if self.mv[0] > 0 else -4)
                    if 0 <= j < len(s.h): s.h[j] = min(s.max, s.h[j] + move * 0.8)
        if self.held and not ctrl:                # Strg losgelassen: werfen
            self.balls.append([mx, my, self.mv[0], self.mv[1], self.held]); self.held = None
        for b in self.balls[:]:
            x, y, vx, vy, r = b; vy += 700 * dt; nx, ny = x + vx * dt, y + vy * dt
            if nx < r or nx > self.W - r: vx = -vx * 0.5; nx = max(r, min(self.W - r, nx))
            ground = None
            for s in self.surfaces.values():
                if s.col(nx) is not None and y + r <= s.y + 3 and ny + r >= s.y: ground = s.y; break
            base = next((m for m in self.men if abs(nx - m[0]) < m[1][-1] and ny + r >= self.top(m)), None)
            if base and vy > 0 and len(base[1]) < 3:          # auf einen Ball gesetzt: Schneemann
                base[1].append(min(r, base[1][-1] * 0.75)); self.balls.remove(b); continue
            if ground is not None:
                if math.hypot(vx, vy) > 750:                  # harter Wurf zerplatzt
                    self.parts += [self.new(nx, ground - 4, random.uniform(-200, 200), -random.uniform(50, 250)) for _ in range(25)]
                else: self.men.append([nx, [r], ground]); del self.men[:-8]
                self.balls.remove(b); continue
            if ny > self.H + 50: self.balls.remove(b); continue
            b[:] = [nx, ny, vx, vy, r]
        for m in self.men[:]:                                 # ohne Boden faellt der Schneemann
            if not any(s.y == m[2] and s.col(m[0]) is not None for s in self.surfaces.values()):
                self.men.remove(m); y = m[2]
                for r in m[1]: y -= r; self.balls.append([m[0], y, random.uniform(-40, 40), 0, r]); y -= r
            elif speed > 900 and math.hypot(mx - m[0], my - (m[2] + self.top(m)) / 2) < 30:   # umgestossen
                self.men.remove(m); self.parts += [self.new(m[0], my, random.uniform(-200, 200), -random.uniform(0, 200)) for _ in range(40)]
    def top(self, m):
        return m[2] - sum(2 * r for r in m[1]) * 0.88

    # ---- Zeichnen ----
    def tick(self):
        now = time.monotonic(); dt = 1 / FPS
        display = Gdk.Display.get_default()
        _, x, y, mask = Gdk.Screen.get_default().get_root_window().get_device_position(display.get_default_seat().get_pointer())
        self.mv = ((x - self.mouse[0]) / dt * 0.6 + self.mv[0] * 0.4, (y - self.mouse[1]) / dt * 0.6 + self.mv[1] * 0.4); self.mouse = (x, y)
        if now - self.last_scan > 0.1: self.scan(); self.last_scan = now
        self.spawn(); self.step(dt, now)
        if self.kind == "snow": self.relax(); self.play(dt, bool(mask & Gdk.ModifierType.CONTROL_MASK))
        self.get_window().raise_()
        # nur neu zeichnen, wo sich etwas tut (schont alte PCs)
        region = cairo.Region()
        def add(x, y, w, h): region.union(cairo.RectangleInt(int(x), int(y), int(w) + 1, int(h) + 1))
        if not self.hidden:
            for p in self.parts: r = p[4] + 3; add(p[0] - r, p[1] - r, 2 * r, 2 * r)
            for s in self.surfaces.values():
                if any(s.h): top = max(s.h) + 8; add(s.x - 6, s.y - top, len(s.h) * STEP + 12, top + 10)
            for d in self.splash: add(d[0] - 3, d[1] - 3, 6, 6)
            for b in self.balls: add(b[0] - b[4] - 2, b[1] - b[4] - 2, 2 * b[4] + 4, 2 * b[4] + 4)
            for m in self.men: add(m[0] - 55, self.top(m) - 30, 110, m[2] - self.top(m) + 34)
            if self.held: add(x - 26, y - 26, 52, 52)
            if self.kind == "rain": add(x - 74, y - 66, 148, 44)
        dirty = region.copy(); dirty.union(self.old); self.old = region
        self.queue_draw_region(dirty); return True
    def ball(self, cr, x, y, r):
        cr.arc(x, y, r, 0, 6.3); g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.2, x, y, r)
        g.add_color_stop_rgb(0, 0.97, 0.97, 0.96); g.add_color_stop_rgb(1, 0.83, 0.84, 0.85); cr.set_source(g); cr.fill()
    def draw(self, _, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        if self.hidden: return True
        k = self.kind
        for s in self.surfaces.values():
            if k == "snow": self.blanket(cr, s); continue
            for i, h in enumerate(s.h):
                if h < 0.5 or not s.visible[i] or k != "leaves": continue
                cr.set_source_rgb(*((0.91, 0.45, 0.1), (0.8, 0.2, 0.1), (0.95, 0.72, 0.1))[i % 3]); cr.arc(s.x + i * STEP + 2, s.y - h / 2, 3.5, 0, 6.3); cr.fill()
        for x, y, vx, vy, size, ph, color in self.parts:
            if k == "snow": cr.set_source_rgba(0.93, 0.96, 1, 0.95); cr.arc(x, y, size, 0, 6.3); cr.fill()
            elif k == "rain": cr.set_source_rgba(0.55, 0.72, 1, 0.65); cr.set_line_width(1.5); cr.move_to(x, y); cr.line_to(x - vx * size / 700, y - size); cr.stroke()
            elif k == "leaves":
                cr.save(); cr.translate(x, y); cr.rotate(math.sin(time.monotonic() * 2 + ph)); cr.scale(1, 0.55)
                cr.set_source_rgb(*color); cr.arc(0, 0, size * 0.8, 0, 6.3); cr.fill(); cr.restore()
            else:
                cr.set_source_rgba(0.7, 0.85, 1, 0.14); cr.arc(x, y, size, 0, 6.3); cr.fill_preserve(); cr.set_source_rgba(0.9, 0.55, 0.85, 0.75); cr.set_line_width(1.3); cr.stroke()
                cr.set_source_rgba(1, 1, 1, 0.8); cr.arc(x - size * 0.35, y - size * 0.35, size * 0.16, 0, 6.3); cr.fill()
        cr.set_source_rgba(0.6, 0.77, 1, 0.8)
        for d in self.splash: cr.arc(d[0], d[1], 1.6, 0, 6.3); cr.fill()
        mx, my = self.mouse
        if k == "rain":
            cr.set_source_rgba(0.91, 0.24, 0.55, 0.85); cr.arc(mx, my - 26, 34, math.pi * 1.1, math.pi * 1.9); cr.set_line_width(5); cr.stroke()
        for b in self.balls: self.ball(cr, b[0], b[1], b[4])
        if self.held: self.ball(cr, mx + 14, my - 10, self.held)
        for x, radii, ground in self.men:
            y = ground
            for r in radii: y -= r; self.ball(cr, x, y + 1, r); y -= r * 0.76
            if len(radii) == 3:               # Arme, Schal, Gesicht und Nase fuer den fertigen Schneemann
                r = radii[-1]; hy = y + r * 0.76; mid = radii[1]; chest = hy + r + mid * 0.6
                cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_source_rgb(0.45, 0.33, 0.24); cr.set_line_width(2)
                for d in (-1, 1):
                    ax, ay = x + d * mid * 0.85, chest; bx, by = x + d * (mid + 14), chest - 9
                    cr.move_to(ax, ay); cr.line_to(bx, by); cr.move_to(bx - d * 5, by + 3); cr.line_to(bx - d * 3, by - 5); cr.stroke()
                cr.set_source_rgb(0.82, 0.38, 0.24); cr.set_line_width(max(4, r * 0.38))
                cr.move_to(x - r * 0.75, hy + r * 0.72); cr.curve_to(x - r * 0.3, hy + r * 1.05, x + r * 0.3, hy + r * 1.05, x + r * 0.75, hy + r * 0.72)
                cr.move_to(x + r * 0.35, hy + r * 0.95); cr.line_to(x + r * 0.55, hy + r * 1.75); cr.stroke()
                cr.set_source_rgb(0.12, 0.12, 0.13)
                for ex in (-0.32, 0.32): cr.arc(x + ex * r, hy - r * 0.22, max(1.4, r * 0.1), 0, 6.3); cr.fill()
                cr.set_source_rgb(0.9, 0.47, 0.18); cr.move_to(x, hy - 1); cr.line_to(x + r * 0.85, hy + 3); cr.line_to(x, hy + 4); cr.fill()
        return True

def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else "snow"
    win = Effects(kind); signal.signal(signal.SIGINT, signal.SIG_DFL); Gtk.main()
if __name__ == "__main__": main()
