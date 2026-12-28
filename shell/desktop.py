"""Desktop-Symbole: verschieben, Auswahlrechteck, Mehrfachauswahl"""
import json
from common import *
POS = os.path.join(CONF, "desktop.json")
class Desktop(Gtk.EventBox):
    def __init__(self, items, size, top, menu_for, menu_bg, icon=48, right=False, grid=True):
        """items: id -> (Name, Bild-Widget, Start)"""
        super().__init__(); self.set_visible_window(False)
        self.W, self.H = size; self.top = top; self.menu_for = menu_for; self.menu_bg = menu_bg
        self.cw, self.ch = max(112, icon + 48), icon + 56; self.right = right; self.grid = grid
        self.fixed = Gtk.Fixed(); self.add(self.fixed)
        self.items = {}; self.sel = set(); self.drag = None; self.band_from = None
        try:
            with open(POS) as f: saved = json.load(f)
        except (OSError, ValueError): saved = {}
        self.pos = {}
        for i in items:
            if i in saved: self.pos[i] = self.free(self.clamp(*saved[i]))
        for i, (name, image, launch) in items.items():
            box = Gtk.Box(orientation=1, spacing=4); box.add(image)
            box.add(Gtk.Label(label=name, wrap=True, justify=2, max_width_chars=13, lines=2, ellipsize=3))
            ev = Gtk.EventBox(); ev.add(box); ev.set_size_request(self.cw - 8, self.ch - 8); ev.get_style_context().add_class("dicon")
            ev.add_events(Gdk.EventMask.BUTTON_MOTION_MASK)
            ev.connect("button-press-event", self.item_press, i); ev.connect("motion-notify-event", self.item_motion); ev.connect("button-release-event", self.item_release)
            if i not in self.pos: self.pos[i] = self.free(None)
            self.fixed.put(ev, *self.pos[i]); self.items[i] = (ev, launch)
        self.band = Gtk.EventBox(); self.band.get_style_context().add_class("band"); self.band.set_no_show_all(True); self.fixed.put(self.band, 0, 0)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("button-press-event", self.bg_press); self.connect("motion-notify-event", self.bg_motion); self.connect("button-release-event", self.bg_release)
    # ---- Raster ----
    def clamp(self, x, y):
        return (max(0, min(int(x), self.W - self.cw + 8)), max(self.top + 8, min(int(y), self.top + self.H - self.ch)))
    def cell(self, x, y):
        x, y = self.clamp(x, y)
        x0 = self.W - self.cw if self.right else 8
        return self.clamp(x0 + round((x - x0) / self.cw) * self.cw, self.top + 8 + round((y - self.top - 8) / self.ch) * self.ch)
    def free(self, want, skip=()):
        """naechstes freies Rasterfeld bei 'want', sonst spaltenweise von links oben"""
        used = {p for i, p in self.pos.items() if i not in skip}
        cells = [(self.W - (c + 1) * self.cw if self.right else 8 + c * self.cw, self.top + 8 + r * self.ch) for c in range(max(1, (self.W - 8) // self.cw)) for r in range(max(1, (self.H - 8) // self.ch))]
        left = [p for p in cells if p not in used] or cells
        if want is None: return left[0]
        if not self.grid: return self.clamp(*want)   # frei: genau dort, wo losgelassen wurde
        w = self.cell(*want)
        return min(left, key=lambda p: (p[0] - w[0]) ** 2 + (p[1] - w[1]) ** 2)
    def save(self):
        os.makedirs(CONF, exist_ok=True)
        try:
            with open(POS) as f: old = json.load(f)
        except (OSError, ValueError): old = {}
        old.update(self.pos)
        with open(POS, "w") as f: json.dump(old, f)
    def move(self, i, p):
        self.pos[i] = p; self.fixed.move(self.items[i][0], *p)
    def arrange(self):
        self.pos = {}
        for i in self.items: self.move(i, self.free(None))
        self.save()
    def select(self, ids):
        self.sel = set(ids)
        for i, (ev, _) in self.items.items():
            c = ev.get_style_context(); (c.add_class if i in self.sel else c.remove_class)("sel")
    # ---- Symbole ----
    def item_press(self, ev, e, i):
        if e.button == 3:
            if i not in self.sel: self.select([i])
            self.menu_for(e, self, i); return True
        if e.button != 1: return True
        if e.type == Gdk.EventType._2BUTTON_PRESS:
            self.drag = None; self.items[i][1](); return True
        if e.type != Gdk.EventType.BUTTON_PRESS: return True
        if e.state & Gdk.ModifierType.CONTROL_MASK: self.select(self.sel ^ {i})
        elif i not in self.sel: self.select([i])
        if i in self.sel: self.drag = (e.x_root, e.y_root, {k: self.pos[k] for k in self.sel}, False)
        return True
    def item_motion(self, ev, e):
        if not self.drag: return True
        x, y, start, moved = self.drag; dx, dy = e.x_root - x, e.y_root - y
        if not moved and abs(dx) + abs(dy) < 6: return True
        self.drag = (x, y, start, True)
        for k, (px, py) in start.items(): self.fixed.move(self.items[k][0], *self.clamp(px + dx, py + dy))
        return True
    def item_release(self, ev, e):
        if self.drag and self.drag[3]:
            x, y, start, _ = self.drag; placed = set(self.items) - set(start)
            for k, (px, py) in start.items():
                p = self.free((px + e.x_root - x, py + e.y_root - y), skip=set(self.items) - placed)
                self.move(k, p); placed.add(k)
            self.save()
        self.drag = None; return True
    # ---- Auswahlrechteck ----
    def bg_press(self, _, e):
        if e.button == 3: self.select([]); self.menu_bg(e, self); return True
        if e.button == 1:
            keep = set(self.sel) if e.state & Gdk.ModifierType.CONTROL_MASK else set()
            self.select(keep); self.band_from = (e.x_root, e.y_root, keep)
        return True
    def bg_motion(self, _, e):
        if not self.band_from: return
        x0, y0, keep = self.band_from
        x, y, w, h = int(min(x0, e.x_root)), int(min(y0, e.y_root)), int(abs(e.x_root - x0)), int(abs(e.y_root - y0))
        self.fixed.move(self.band, x, y); self.band.set_size_request(max(w, 1), max(h, 1)); self.band.show()
        self.select(keep | {i for i, (px, py) in self.pos.items() if px < x + w and px + self.cw - 8 > x and py < y + h and py + self.ch - 8 > y})
    def bg_release(self, *_):
        self.band_from = None; self.band.hide()
