"""Von oben herunterziehen: weichgezeichneter Bildschirm mit Widgets"""
import cairo, datetime, json, locale, math, os, re, threading, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from common import *
from i18n import tr, LANG

try: locale.setlocale(locale.LC_TIME, "")
except locale.Error: pass
WIDGETS = [("clock", "Uhr"), ("weather", "Wetter"), ("calendar", "Kalender"), ("news", "Nachrichten"), ("system", "System"), ("notes", "Notizen")]
NEWS = "https://www.tagesschau.de/xml/rss2"
NOTES = os.path.join(CONF, "notizen.txt")
CSS = b"""
.drop label { color:white; text-shadow:0 0 6px rgba(255,95,174,0.9), 0 0 18px rgba(232,62,140,0.7); }
.drop .head { font-size:10pt; color:#ffc2de; letter-spacing:3px; }
.drop .big { font-size:86pt; font-weight:300; text-shadow:0 0 12px #ff8ac1, 0 0 36px #e83e8c, 0 0 70px #a43cff; }
.drop .mid { font-size:36pt; font-weight:300; }
.drop button.news, .drop button.news:active { background:transparent; border-color:transparent; box-shadow:none; padding:3px; margin:0; }
.drop button.news:hover label { text-shadow:0 0 4px white, 0 0 14px #ff5fae, 0 0 28px #e83e8c; }
.drop textview, .drop textview text { background:transparent; color:white; caret-color:#ff8ac1; }
.drop textview text { text-shadow:0 0 8px #e83e8c; }
"""
cache = {}     # Adresse -> (Zeit, Daten)
def fetch(url):
    if url in cache and time.time() - cache[url][0] < 900: return cache[url][1]
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Bonbon"}), timeout=8) as r: data = r.read(2000000)
    cache[url] = (time.time(), data); return data
def later(work, show, fail):
    """Im Hintergrund laden, danach im Fenster anzeigen"""
    def run():
        try: result = work()
        except Exception: GLib.idle_add(fail); return
        GLib.idle_add(show, result)
    threading.Thread(target=run, daemon=True).start()
SKY = {0: "☀", 1: "🌤", 2: "⛅", 3: "☁", 45: "🌫", 48: "🌫", 71: "❄", 73: "❄", 75: "❄", 77: "❄", 85: "❄", 86: "❄", 95: "⛈", 96: "⛈", 99: "⛈"}
def weather(city):
    q = urllib.parse.urlencode({"name": city, "count": 1, "language": LANG if LANG in ("de", "en", "es") else "en"})
    place = json.loads(fetch("https://geocoding-api.open-meteo.com/v1/search?" + q))["results"][0]
    q = urllib.parse.urlencode({"latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto", "forecast_days": 4,
        "current": "temperature_2m,weather_code", "daily": "weather_code,temperature_2m_max,temperature_2m_min"})
    return place["name"], json.loads(fetch("https://api.open-meteo.com/v1/forecast?" + q))
def headlines(url):
    if not url.startswith(("http://", "https://")): raise ValueError
    root = ET.fromstring(fetch(url)); out = []
    for i in list(root.iter("item"))[:5]:
        raw = "".join((e.text or "") + " " + e.get("url", "") for e in i.iter())
        m = re.search(r"""https?://[^"'<> ]+?\.(?:jpe?g|png|webp)(?:\?[^"'<> ]*)?""", raw); picture = None
        if m:
            try: picture = fetch(m.group(0).replace("&amp;", "&"))
            except Exception: pass
        out.append((i.findtext("title", "").strip(), i.findtext("link", "").strip(), picture))
    return out
def orb(cr, x, y, r, rgb, strength=0.6):
    g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *rgb, strength); g.add_color_stop_rgba(1, *rgb, 0)
    cr.set_source(g); cr.arc(x, y, r, 0, 2 * math.pi); cr.fill()
def neon(cr, rgb, width):
    """Aktuellen Pfad mit Leuchten nachzeichnen"""
    cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for extra, a in ((14, 0.07), (8, 0.14), (4, 0.28), (0, 1.0)):
        cr.set_line_width(width + extra); cr.set_source_rgba(*rgb, a); cr.stroke_preserve()
    cr.new_path()
def art(width, height, draw):
    d = Gtk.DrawingArea(); d.set_size_request(width, height); d.connect("draw", lambda _, cr: draw(cr) or False); return d
def weather_art(code):
    """Selbst gezeichnetes Wetterbild"""
    def draw(cr):
        sun, white, blue = (1.0, 0.78, 0.3), (0.92, 0.94, 1.0), (0.45, 0.75, 1.0)
        if code < 3:
            x, y = (75, 70) if code == 0 else (95, 52)
            orb(cr, x, y, 70, sun, 0.55); cr.arc(x, y, 24, 0, 2 * math.pi); neon(cr, sun, 4)
            for k in range(8):
                a = k * math.pi / 4; cr.move_to(x + 34 * math.cos(a), y + 34 * math.sin(a)); cr.line_to(x + 45 * math.cos(a), y + 45 * math.sin(a)); neon(cr, sun, 3)
        if code == 0: return
        orb(cr, 72, 70, 72, (0.6, 0.55, 1.0), 0.35)
        cr.new_sub_path(); cr.arc(48, 80, 22, 0.5 * math.pi, 1.5 * math.pi); cr.arc(73, 62, 28, math.pi, 1.85 * math.pi); cr.arc(102, 80, 22, 1.4 * math.pi, 0.5 * math.pi); cr.close_path()
        cr.set_source_rgba(0.16, 0.07, 0.2, 0.9); cr.fill_preserve(); neon(cr, white, 3)
        snow = code in (71, 73, 75, 77, 85, 86); rain = code >= 51 and not snow
        for n, x in enumerate((50, 75, 100)):
            y = 118 + (n % 2) * 8
            if snow:
                for k in range(3):
                    a = k * math.pi / 3; cr.move_to(x - 7 * math.cos(a), y - 7 * math.sin(a)); cr.line_to(x + 7 * math.cos(a), y + 7 * math.sin(a))
                neon(cr, white, 1.5)
            elif rain: cr.move_to(x + 3, y - 9); cr.line_to(x - 3, y + 9); neon(cr, blue, 2.5)
    return art(150, 145, draw)
def cpu():
    with open("/proc/stat") as f: v = [int(x) for x in f.readline().split()[1:9]]
    return sum(v), v[3] + v[4]
def memory():
    with open("/proc/meminfo") as f: m = {l.split(":")[0]: int(l.split()[1]) for l in f}
    return 1 - m["MemAvailable"] / m["MemTotal"]

AW, AH = 180, 36   # Groesse des Pfeils
class Drop:
    def __init__(self):
        self.win = None; self.timers = []; self.from_y = None
        p = Gtk.CssProvider(); p.load_from_data(recolor(CSS.decode(), load()["palette"]).encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 800)
        # unsichtbarer Griffstreifen am oberen Rand
        s = self.strip = Gtk.Window(type=Gtk.WindowType.POPUP); v = s.get_screen().get_rgba_visual()
        if v: s.set_visual(v)
        s.set_app_paintable(True); s.connect("draw", self.clear)
        s.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        s.connect("button-press-event", lambda _, e: setattr(self, "from_y", e.y_root))
        s.connect("button-release-event", lambda *_: setattr(self, "from_y", None))
        s.connect("motion-notify-event", self.pull)
        s.connect("scroll-event", lambda _, e: e.direction == Gdk.ScrollDirection.DOWN and self.open())
        GLib.timeout_add(1000, self.keep)
        # Pfeil (breites V): erscheint, wenn die Maus oben ankommt; anklicken oder herunterziehen oeffnet
        a = self.arrow = Gtk.Window(type=Gtk.WindowType.POPUP); av = a.get_screen().get_rgba_visual()
        if av: a.set_visual(av)
        a.set_app_paintable(True); a.set_default_size(AW, AH); a.connect("draw", self.draw_arrow)
        a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_MOTION_MASK)
        a.connect("button-press-event", self.arrow_press); a.connect("motion-notify-event", self.arrow_drag); a.connect("button-release-event", self.arrow_release)
        self.grabbed = None; self.since = 0.0
        GLib.timeout_add(80, self.watch)
    def top(self):
        c = load(); return c["panel_size"] if c["panel_top"] else 0
    def watch(self):
        a = self.arrow; screen = Gdk.Screen.get_default()
        if self.grabbed is not None: return True
        _, x, y, mask = screen.get_root_window().get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())
        left = (screen.get_width() - AW) // 2; top = self.top(); shown = a.get_visible()
        near = y < top + 16 or (shown and y < top + AH + 24 and left - 60 < x < left + AW + 60)
        held = mask & Gdk.ModifierType.BUTTON1_MASK   # z.B. beim Fensterziehen nicht stoeren
        if near and (shown or not held) and not self.win and load()["dropdown"]:
            if not shown: self.since = time.monotonic(); a.move(left, top); a.show(); a.get_window().set_cursor(Gdk.Cursor.new_from_name(a.get_display(), "pointer"))
            a.get_window().raise_(); a.queue_draw()
        elif shown: a.hide()
        return True
    def draw_arrow(self, _, cr):
        t = time.monotonic(); fade = min(1, (t - self.since) / 0.2); bob = 2 * math.sin(t * 5)
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0.004); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.push_group()
        cr.set_source_rgba(0.12, 0.03, 0.12, 0.7); cr.move_to(0, 0); cr.line_to(AW, 0); cr.curve_to(AW - 25, 0, AW - 30, AH, AW - 60, AH); cr.line_to(60, AH); cr.curve_to(30, AH, 25, 0, 0, 0); cr.fill()
        cr.move_to(AW / 2 - 30, 11 + bob); cr.line_to(AW / 2, 24 + bob); cr.line_to(AW / 2 + 30, 11 + bob); neon(cr, (1.0, 0.54, 0.76), 4)
        cr.pop_group_to_source(); cr.paint_with_alpha(fade); return True
    def arrow_press(self, _, e):
        if e.button == 1: self.grabbed = e.y_root
        return True
    def arrow_drag(self, a, e):
        if self.grabbed is not None:
            dy = max(0, e.y_root - self.grabbed); a.move((a.get_screen().get_width() - AW) // 2, int(self.top() + dy)); a.queue_draw()
            if dy > 60: self.grabbed = None; a.hide(); self.open()
        return True
    def arrow_release(self, a, e):
        if self.grabbed is None: return True
        dy = e.y_root - self.grabbed; self.grabbed = None; a.hide()
        if dy < 8: self.open()   # einfacher Klick
        return True
    def clear(self, _, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0.004); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER); return False
    def keep(self):
        """Streifen an die Einstellung anpassen und oben halten"""
        if load()["dropdown"] and not self.win:
            self.strip.resize(Gdk.Screen.get_default().get_width(), 4); self.strip.move(0, 0); self.strip.show(); self.strip.get_window().raise_()
        else: self.strip.hide()
        return True
    def pull(self, _, e):
        if self.from_y is not None and e.y_root - self.from_y > 60: self.from_y = None; self.open()

    def open(self):
        if self.win: return True
        root = Gdk.get_default_root_window(); s = Gdk.Screen.get_default(); W, H = s.get_width(), s.get_height()
        shot = Gdk.pixbuf_get_from_window(root, 0, 0, W, H)
        # Weichzeichnen: stark verkleinern und wieder vergroessern
        small = shot.scale_simple(W // 12, H // 12, GdkPixbuf.InterpType.BILINEAR).scale_simple(W // 24, H // 24, GdkPixbuf.InterpType.BILINEAR)
        blur = small.scale_simple(W // 8, H // 8, GdkPixbuf.InterpType.BILINEAR).scale_simple(W, H, GdkPixbuf.InterpType.BILINEAR)
        self.arrow.hide(); w = self.win = Gtk.Window(type=Gtk.WindowType.POPUP); w.get_style_context().add_class("drop")
        v = s.get_rgba_visual()
        if v: w.set_visual(v)
        w.set_app_paintable(True); w.set_default_size(W, H); w.move(0, 0); self.t = 0.0; self.strip.hide()
        def background(_, cr):
            e = 1 - (1 - self.t) ** 3
            cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
            cr.rectangle(0, 0, W, H * e); cr.clip(); Gdk.cairo_set_source_pixbuf(cr, blur, 0, 0); cr.paint()
            cr.set_source_rgba(0.06, 0.01, 0.09, 0.74); cr.paint()
            for px, py, pr, rgb in ((0.5, 0.12, 0.32, (0.91, 0.24, 0.55)), (0.12, 0.3, 0.24, (0.35, 0.3, 1.0)), (0.88, 0.3, 0.22, (0.65, 0.2, 0.95)), (0.3, 0.85, 0.28, (1.0, 0.4, 0.6))):
                orb(cr, W * px, H * py, W * pr, rgb, 0.3 * e)
            return False
        w.connect("draw", background)
        # frei komponiert statt Raster: Plaetze als Anteil des Bildschirms
        sc = Gtk.Fixed(); w.add(sc); on = load()["widgets"]
        places = {"clock": (0.50, 0.03), "calendar": (0.50, 0.31), "weather": (0.15, 0.09), "system": (0.84, 0.13), "news": (0.29, 0.51), "notes": (0.77, 0.58)}
        def placer(px, py):
            def move(box, a):
                x = max(10, min(W - a.width - 10, int(W * px - a.width / 2))); y = max(10, min(H - a.height - 10, int(H * py)))
                if getattr(box, "at", None) != (x, y): box.at = (x, y); GLib.idle_add(lambda: box.get_parent() is sc and sc.move(box, x, y) and False)
            return move
        for key, title in WIDGETS:
            if key not in on: continue
            box = Gtk.Box(orientation=1, spacing=4); box.connect("size-allocate", placer(*places[key]))
            if key not in ("clock", "calendar", "weather"):
                head = Gtk.Label(label=tr(title).upper(), xalign=0); head.get_style_context().add_class("head"); box.add(head)
            getattr(self, key)(box); sc.put(box, int(W * places[key][0]) - 150, int(H * places[key][1]))
        sc.set_opacity(0); w.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (self.close() or True))
        # Klick ins Leere oder nach oben wischen schliesst
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        start = {"y": None}
        w.connect("button-press-event", lambda _, e: start.update(y=e.y_root) or True)
        w.connect("button-release-event", lambda *_: start["y"] is not None and self.close())
        def grab(*_):
            def attempt(n=[0]):
                n[0] += 1
                return bool(self.win is w and Gdk.Display.get_default().get_default_seat().grab(w.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) != Gdk.GrabStatus.SUCCESS and n[0] < 20)
            if attempt(): GLib.timeout_add(50, attempt)
        w.connect("map-event", grab); w.show_all()
        began = time.monotonic()
        def slide():
            if self.win is not w: return False
            self.t = min(1, (time.monotonic() - began) / 0.3); sc.set_opacity(self.t); w.queue_draw(); return self.t < 1
        GLib.timeout_add(16, slide); return True
    def close(self):
        if not self.win: return
        for t in self.timers: GLib.source_remove(t)
        self.timers = []; Gdk.Display.get_default().get_default_seat().ungrab(); self.win.destroy(); self.win = None
    def every(self, seconds, fn):
        fn(); self.timers.append(GLib.timeout_add_seconds(seconds, lambda: fn() or True))
    def label(self, box, text="", cls=None, **kw):
        l = Gtk.Label(label=text, xalign=0, **kw)
        if cls: l.get_style_context().add_class(cls)
        box.add(l); return l

    # ---- Widgets ----
    def clock(self, box):
        t = self.label(box, cls="big"); d = self.label(box); t.set_xalign(0.5); d.set_xalign(0.5)
        self.every(1, lambda: (t.set_text(time.strftime("%H:%M")), d.set_text(time.strftime("%A, %d. %B"))) and None)
    def calendar(self, box):
        """Die Woche als Perlenkette, heute leuchtet"""
        today = datetime.date.today(); monday = today - datetime.timedelta(today.weekday())
        def draw(cr):
            cr.move_to(25, 44); cr.curve_to(130, 74, 290, 74, 395, 44); cr.set_source_rgba(1, 0.6, 0.8, 0.35); cr.set_line_width(1.5); cr.stroke()
            cr.select_font_face("Ubuntu")
            for i in range(7):
                day = monday + datetime.timedelta(i); t = i / 6; x = 25 + 370 * t; y = 44 + 90 * t * (1 - t)
                if day == today: orb(cr, x, y, 34, (1.0, 0.35, 0.65), 0.95)
                cr.arc(x, y, 15 if day == today else 3, 0, 2 * math.pi); cr.set_source_rgba(1, 1, 1, 1 if day == today else 0.7); cr.fill()
                for text, ty, size in ((day.strftime("%a"), y - 24, 11), (str(day.day), y + (5 if day == today else 24), 14)):
                    cr.set_font_size(size); e = cr.text_extents(text); cr.move_to(x - e.width / 2, ty)
                    cr.set_source_rgb(*((0.55, 0.05, 0.3) if day == today and size == 14 else (1, 1, 1))); cr.show_text(text)
        box.add(art(420, 100, draw))
    def system(self, box):
        values = [0.0, 0.0, 0.0]; last = [cpu()]; colours = ((1.0, 0.4, 0.68), (0.66, 0.45, 1.0), (0.35, 0.8, 1.0))
        def draw(cr):
            for k, (v, c) in enumerate(zip(values, colours)):
                r = 76 - k * 20; cr.arc(90, 90, r, 0, 2 * math.pi); cr.set_source_rgba(*c, 0.13); cr.set_line_width(7); cr.stroke()
                cr.arc(90, 90, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * max(0.01, v)); neon(cr, c, 7)
        d = art(180, 180, draw); box.add(d)
        legend = Gtk.Box(spacing=12); box.add(legend); labels = []
        for ic, c in zip(("utilities-system-monitor-symbolic", "media-flash-symbolic", "drive-harddisk-symbolic"), colours):
            h = Gtk.Box(spacing=4); im = icon(ic, 16); im.override_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(*c, 1)); h.add(im)
            l = Gtk.Label(); h.add(l); legend.add(h); labels.append(l)
        def update():
            total, idle = cpu(); dt = total - last[0][0]; di = idle - last[0][1]; last[0] = (total, idle)
            disk = os.statvfs(os.path.expanduser("~"))
            values[:] = [max(0, min(1, v)) for v in (1 - di / dt if dt else 0, memory(), 1 - disk.f_bavail / disk.f_blocks)]
            for l, v in zip(labels, values): l.set_text("%d %%" % round(v * 100))
            d.queue_draw()
        self.every(2, update)
    def weather(self, box):
        city = load()["city"].strip()
        status = self.label(box, tr("Lädt …") if city else tr("Trage deinen Ort unter Einstellungen → Dropdown ein."), wrap=True, max_width_chars=26)
        if not city: box.pack_start(weather_art(2), False, False, 0); return
        def show(r):
            if not box.get_parent(): return
            name, d = r; status.destroy(); c = d["current"]; day = d["daily"]
            top = Gtk.Box(spacing=6); top.add(weather_art(c["weather_code"])); t = Gtk.Label(label="%d°" % round(c["temperature_2m"]))
            t.get_style_context().add_class("mid"); top.add(t); box.add(top); self.label(box, name)
            for i in range(1, len(day["time"])):
                self.label(box, "%s   %s   %d° / %d°" % (datetime.date.fromisoformat(day["time"][i]).strftime("%a"), SKY.get(day["weather_code"][i], "🌧"),
                    round(day["temperature_2m_max"][i]), round(day["temperature_2m_min"][i])))
            box.show_all()
        later(lambda: weather(city), show, lambda: status.set_text(tr("Keine Daten. Internet und Ort prüfen.")))
    def news(self, box):
        status = self.label(box, tr("Lädt …"))
        def thumb(data):
            pix = None
            if data:
                try:
                    loader = GdkPixbuf.PixbufLoader(); loader.write(data); loader.close(); pix = loader.get_pixbuf()
                except GLib.Error: pass
            def draw(cr):
                orb(cr, 32, 32, 34, (1.0, 0.35, 0.65), 0.7); cr.arc(32, 32, 23, 0, 2 * math.pi)
                if pix:
                    cr.save(); cr.clip_preserve(); f = 46 / min(pix.get_width(), pix.get_height())
                    cr.translate(32 - pix.get_width() * f / 2, 32 - pix.get_height() * f / 2); cr.scale(f, f)
                    Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0); cr.paint(); cr.restore()
                else: cr.set_source_rgba(0.2, 0.08, 0.22, 0.9); cr.fill_preserve()
                neon(cr, (1.0, 0.55, 0.78), 1.5)
                if not pix:
                    for y, x in ((26, 41), (32, 41), (38, 35)): cr.move_to(23, y); cr.line_to(x, y); neon(cr, (1, 1, 1), 1.2)
            return art(64, 64, draw)
        def show(items):
            if not box.get_parent(): return
            status.destroy()
            for n, (title, link, picture) in enumerate(items):
                row = Gtk.Box(spacing=8); row.add(thumb(picture)); row.add(Gtk.Label(label=title, xalign=0, wrap=True, lines=2, ellipsize=3, max_width_chars=36))
                b = Gtk.Button(); b.get_style_context().add_class("news"); b.add(row)
                b.set_margin_start((0, 26, 40, 26, 0)[n % 5]); box.add(b)      # im Bogen versetzt
                if link.startswith(("http://", "https://")):
                    b.connect("clicked", lambda _, u=link: (self.close(), subprocess.Popen(["xdg-open", u])))
            box.show_all()
        later(lambda: headlines(load()["feed"] or NEWS), show, lambda: status.set_text(tr("Keine Daten. Internet prüfen.")))
    def notes(self, box):
        v = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD, left_margin=8, right_margin=8, top_margin=8)
        try:
            with open(NOTES) as f: v.get_buffer().set_text(f.read())
        except OSError: pass
        def save_notes(b):
            os.makedirs(CONF, exist_ok=True)
            with open(NOTES, "w") as f: f.write(b.get_text(b.get_start_iter(), b.get_end_iter(), True))
        v.get_buffer().connect("changed", save_notes)
        sc = Gtk.ScrolledWindow(); sc.set_size_request(320, 150); sc.add(v); box.add(sc)
        def line(cr):
            cr.move_to(8, 8); cr.curve_to(90, 2, 200, 16, 310, 6); neon(cr, (1.0, 0.4, 0.68), 1.5)
        box.add(art(320, 20, line))
