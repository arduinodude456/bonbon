#!/usr/bin/env python3
"""Windows+Leertaste: Fensteruebersicht, Befehle und „Ich will …" mit lokaler KI"""
import cairo, json, math, re, time, signal, threading, difflib, shlex, shutil, urllib.request
from common import *
from i18n import tr
import sorter
gi.require_version("Wnck", "3.0"); gi.require_version("GdkX11", "3.0")
from gi.repository import Wnck, GdkX11
HOME = os.path.expanduser("~"); PID = os.path.join(CONF, "palette.pid"); RECIPES = os.path.join(CONF, "recipes.json")

# ---- Befehle: id -> (Anzeige, Formulierungen, Programm) ----
def sh(*c): return lambda: subprocess.Popen(list(c))
def py(name, *a): return lambda: subprocess.Popen([sys.executable, os.path.join(BASE, "shell", name + ".py"), *a])
SINK = "@DEFAULT_AUDIO_SINK@"
COMMANDS = {
    "leiser": (tr("Ton leiser"), "ton leiser", sh("wpctl", "set-volume", SINK, "10%-")),
    "lauter": (tr("Ton lauter"), "ton lauter", sh("wpctl", "set-volume", "-l", "1.0", SINK, "10%+")),
    "stumm": (tr("Ton aus / an"), "ton stumm|ton aus|ton an", sh("wpctl", "set-mute", SINK, "toggle")),
    "wlan_aus": (tr("WLAN ausschalten"), "wlan aus|internet aus", sh("nmcli", "radio", "wifi", "off")),
    "wlan_an": (tr("WLAN einschalten"), "wlan an|internet an", sh("nmcli", "radio", "wifi", "on")),
    "foto": (tr("Bildschirmfoto"), "bildschirmfoto|screenshot", py("screenshot", "area")),
    "aufraeumen": (tr("Dateien aufräumen"), "aufräumen|dateien sortieren", py("sorter")),
    "einstellungen": (tr("Einstellungen"), "einstellungen", py("settings")),
    "dateien": (tr("Dateien öffnen"), "dateien|ordner öffnen", py("files")),
    "terminal": (tr("Terminal"), "terminal|konsole", py("terminal")),
    "standby": (tr("Standby"), "standby|schlafen", sh("systemctl", "suspend")),
    "neustart": (tr("Neu starten"), "neustart|neu starten", sh("systemctl", "reboot")),
    "aus": (tr("PC ausschalten"), "ausschalten|herunterfahren|pc aus|pc ausschalten", sh("systemctl", "poweroff")),
}
ASK = ("standby", "neustart", "aus")
# verschiedene Woerter, gleiche Bedeutung (wirkt auch ohne KI)
SAME = {"lautstärke": "ton", "sound": "ton", "audio": "ton", "musik": "ton", "runter": "leiser", "niedriger": "leiser", "weniger": "leiser",
    "hoch": "lauter", "höher": "lauter", "mehr": "lauter", "wifi": "wlan", "ausmachen": "aus", "anmachen": "an", "einschalten": "an"}
FILLER = "bitte mach mache den die das mal etwas".split()
def norm(t): return " ".join(SAME.get(w, w) for w in re.findall(r"[\wäöüß]+", t.lower()) if w not in FILLER)
def match(text):
    q = norm(text); scored = []
    for i, (title, phrases, _) in COMMANDS.items():
        best = 0
        for p in [*phrases.split("|"), tr(title)]:
            p = norm(p)
            s = 1.0 if q == p or sorted(q.split()) == sorted(p.split()) else 0.8 if len(q) > 1 and p.startswith(q) else difflib.SequenceMatcher(None, q, p).ratio() * 0.9
            best = max(best, s)
        if best >= 0.7: scored.append((best, i))
    return [(s, i) for s, i in sorted(scored, reverse=True)]

# ---- „Ich will …": Arbeitsplaetze ----
# Fenster: [Programm, Platz]; Plaetze: full, left, right, right_top, right_bottom. {ordner} und {datei} werden ersetzt
DEFAULTS_R = {
    "website": {"titel": tr("Website programmieren"), "worte": "website webseite homepage html web retejon situm 网站", "ordner": "Dokumente/Websites", "datei": "index.html",
        "inhalt": "<!doctype html>\n<html lang=\"de\">\n<meta charset=\"utf-8\">\n<title>Meine Seite</title>\n<h1>Hallo!</h1>\n</html>\n",
        "fenster": [["geany -i {datei}", "left"], ["epiphany-browser --new-window {datei}", "right_top"], ["@files {ordner}", "right_bottom"]]},
    "python": {"titel": tr("Python programmieren"), "worte": "python programmieren skript code programar programi 编程", "ordner": "Dokumente/Python", "datei": "main.py",
        "inhalt": "print(\"Hallo\")\n", "fenster": [["geany -i {datei}", "left"], ["@terminal", "right_top"], ["@files {ordner}", "right_bottom"]]},
    "schreiben": {"titel": tr("Text schreiben"), "worte": "text schreiben aufsatz brief write escribir skribi scribere 写", "ordner": "Dokumente/Texte",
        "fenster": [["abiword", "left"], ["epiphany-browser --new-window https://de.wikipedia.org", "right"]]},
    "recherche": {"titel": tr("Recherchieren"), "worte": "recherchieren hausaufgaben lernen referat research homework investigar esplori 作业",
        "fenster": [["epiphany-browser --new-window https://de.wikipedia.org", "left"], ["abiword", "right"]]},
}
def recipes():
    try:
        with open(RECIPES) as f: return json.load(f)
    except OSError:
        os.makedirs(CONF, exist_ok=True)
        with open(RECIPES, "w") as f: json.dump(DEFAULTS_R, f, indent=2, ensure_ascii=False)
    except ValueError: pass
    return DEFAULTS_R
def recipe_match(text):
    words = set(re.findall(r"[a-zäöüß]+|网站|编程|写|作业", text.lower()))
    best = max(recipes().items(), key=lambda kv: len(words & set(kv[1]["worte"].split())))
    return best[0] if words & set(best[1]["worte"].split()) else None

# ---- lokale KI ----
class AI:
    proc = None
    def start(self):
        if sorter.installed() and not self.proc:
            self.proc = subprocess.Popen([sorter.SERVER, "-m", sorter.MODEL, "--host", "127.0.0.1", "--port", str(sorter.PORT + 1), "-c", "1024"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def stop(self):
        if self.proc: self.proc.terminate()
    def choose(self, text, options):
        """options: id -> Beschreibung. Antwort ist eine id oder None (durch die Grammatik erzwungen)"""
        url = "http://127.0.0.1:%d" % (sorter.PORT + 1)
        for _ in range(60):
            try: urllib.request.urlopen(url + "/health", timeout=2); break
            except OSError: time.sleep(0.5)
        body = {"temperature": 0, "max_tokens": 12, "grammar": "root ::= " + " | ".join('"%s"' % k for k in [*options, "nichts"]), "messages": [
            {"role": "system", "content": "Wähle die passende Aktion. Antworte nur mit der Kennung, sonst mit nichts.\n" + "\n".join("%s: %s" % kv for kv in options.items())},
            {"role": "user", "content": text}]}
        r = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=60) as a: t = json.load(a)["choices"][0]["message"]["content"].strip()
        return t if t in options else None

# ---- Fenster anordnen ----
def slot(name):
    s = Gdk.Screen.get_default(); c = load(); W, P = s.get_width(), c["panel_size"]; H = s.get_height() - P; y = P if c["panel_top"] else 0; w, h = W // 2, H // 2
    return {"full": (0, y, W, H), "left": (0, y, w, H), "right": (w, y, W - w, H), "right_top": (w, y, W - w, h), "right_bottom": (w, y + h, W - w, H - h)}.get(name, (0, y, W, H))
def build(key):
    """Arbeitsplatz oeffnen; jedes neue Fenster kommt auf seinen Platz"""
    r = recipes()[key]; folder = os.path.join(HOME, r.get("ordner", "Dokumente")); path = ""
    if r.get("datei"):
        folder = sorter.free(os.path.join(folder, time.strftime("%Y-%m-%d"))); path = os.path.join(folder, r["datei"])
    os.makedirs(folder, exist_ok=True)
    if path:
        with open(path, "w") as f: f.write(r.get("inhalt", ""))
    screen = Wnck.Screen.get_default(); ctx = GLib.MainContext.default()
    def wait(t):
        end = time.monotonic() + t
        while time.monotonic() < end:
            while ctx.iteration(False): pass
            time.sleep(0.05)
    missing = []
    for cmd, place in r["fenster"]:
        screen.force_update(); old = {w.get_xid() for w in screen.get_windows()}
        args = [a.replace("{datei}", path).replace("{ordner}", folder) for a in shlex.split(cmd)]
        if args[0].startswith("@"): args = [sys.executable, os.path.join(BASE, "shell", args[0][1:] + ".py"), *args[1:]]
        if not shutil.which(args[0]): missing.append(args[0]); continue
        subprocess.Popen(args, start_new_session=True)
        for _ in range(100):   # hoechstens 20 s auf das Fenster warten
            wait(0.2); new = [w for w in screen.get_windows() if w.get_xid() not in old and not w.is_skip_tasklist()]
            if new:
                wait(0.5); subprocess.run(["wmctrl", "-i", "-r", hex(new[-1].get_xid()), "-e", "0,%d,%d,%d,%d" % slot(place)]); break
    if missing: notify("Nicht installiert", ", ".join(missing))

# ---- Oberflaeche ----
STYLE = b"""
.palette entry { font-size:19pt; padding:12px 24px; border-radius:30px; border:2px solid #ff8ac1; background:rgba(30,14,28,0.92); color:white; caret-color:white; animation: glow 1.6s ease-in-out infinite alternate; }
@keyframes glow { from { box-shadow: 0 0 8px 1px #e83e8c; } to { box-shadow: 0 0 30px 8px #ff5fae; } }
.palette button { background:rgba(255,255,255,0.10); border:2px solid rgba(255,255,255,0.18); color:white; border-radius:16px; }
.palette button:hover, .palette button:focus { background:rgba(232,62,140,0.55); border-color:#ff8ac1; }
.palette label { color:white; }
"""
class Palette(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        theme(); p = Gtk.CssProvider(); p.load_from_data(recolor(STYLE.decode(), load()["palette"]).encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 800)
        self.ai = AI(); self.hit = None; self.closing = False; s = Gdk.Screen.get_default(); W, H = s.get_width(), s.get_height()
        self.get_style_context().add_class("palette"); self.set_default_size(W, H); self.move(0, 0); self.set_app_paintable(True)
        thumbs = self.thumbs(W)   # vor dem Anzeigen aufnehmen
        box = Gtk.Box(orientation=1, spacing=14, margin=40); self.add(box)
        self.entry = Gtk.Entry(placeholder_text=tr("Befehl, App oder „Ich will …“"), halign=3, width_chars=38); box.add(self.entry)
        self.result = Gtk.Label(); box.add(self.result)
        sc = Gtk.ScrolledWindow(); sc.add(thumbs); box.pack_start(sc, True, True, 0)
        self.entry.connect("changed", self.typed); self.entry.connect("activate", self.enter)
        self.connect("draw", self.background); self.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (self.close_all() or True))
        self.connect("map-event", self.grab); self.show_all(); self.entry.grab_focus()
        GLib.timeout_add(50, lambda: self.queue_draw() or True); self.ai.start()
    def thumbs(self, W):
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, valign=1, max_children_per_line=max(2, W // 320), column_spacing=18, row_spacing=18)
        screen = Wnck.Screen.get_default(); screen.force_update(); display = Gdk.Display.get_default()
        for w in screen.get_windows():
            if w.is_skip_tasklist(): continue
            pix = None
            if not w.is_minimized():
                try:
                    g = GdkX11.X11Window.foreign_new_for_display(display, w.get_xid())
                    pix = Gdk.pixbuf_get_from_window(g, 0, 0, g.get_width(), g.get_height())
                except (TypeError, GLib.Error): pass
            if pix:
                f = min(280 / pix.get_width(), 180 / pix.get_height()); pix = pix.scale_simple(max(1, int(pix.get_width() * f)), max(1, int(pix.get_height() * f)), GdkPixbuf.InterpType.BILINEAR)
            else: pix = w.get_icon()
            v = Gtk.Box(orientation=1, spacing=6); v.add(Gtk.Image.new_from_pixbuf(pix)); v.add(Gtk.Label(label=w.get_name()[:32]))
            b = Gtk.Button(); b.add(v); b.set_size_request(300, 220); b.connect("clicked", lambda _, w=w: self.go(lambda: w.activate(Gtk.get_current_event_time()))); flow.add(b)
        return flow
    def background(self, _, cr):
        a = self.get_allocation(); W, H = a.width, a.height; t = time.monotonic()
        cr.set_source_rgb(0.08, 0.03, 0.09); cr.paint()
        for x, y, rgb, speed in ((0.2, 0.25, (0.91, 0.24, 0.55), 1.3), (0.8, 0.75, (0.45, 0.2, 0.9), 0.9), (0.55, 0.05, (1.0, 0.45, 0.65), 1.7)):
            k = 0.5 + 0.5 * math.sin(t * speed); r = W * (0.25 + 0.12 * k)
            g = cairo.RadialGradient(x * W, y * H, 0, x * W, y * H, r); g.add_color_stop_rgba(0, *rgb, 0.30 + 0.25 * k); g.add_color_stop_rgba(1, *rgb, 0)
            cr.set_source(g); cr.paint()
        return False
    def grab(self, *_):
        def attempt(n=[0]):
            ok = Gdk.Display.get_default().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) == Gdk.GrabStatus.SUCCESS
            n[0] += 1; return not ok and n[0] < 20
        if attempt(): GLib.timeout_add(50, attempt)
    def apps(self, q):
        q = re.sub(r"^(öffne|starte) ", "", q.lower().strip())
        return next((a for a in Gio.AppInfo.get_all() if a.should_show() and len(q) > 1 and a.get_display_name().lower().startswith(q)), None)
    def command(self, i):
        title, _, run = COMMANDS[i]
        def do():
            if i not in ASK or confirm(None, title + "?"): run()
        return title, do
    def find(self, text):
        """(Anzeige, Aktion) nach festen Regeln, sonst None"""
        if re.match(r"\s*(ich (will|möchte)\b|i want\b|quiero\b|mi volas\b|volo\b|我想|我要)", text.lower()):
            k = recipe_match(text); return (recipes()[k]["titel"], lambda: build(k)) if k else None
        m = match(text)
        if m and m[0][0] >= 0.8: return self.command(m[0][1])
        a = self.apps(text)
        if a: return a.get_display_name(), lambda: a.launch([], None)
        return self.command(m[0][1]) if m else None
    def typed(self, e):
        text = e.get_text(); self.hit = self.find(text) if text.strip() else None
        self.result.set_text("⏎  " + self.hit[0] if self.hit else tr("⏎  KI fragen") if text.strip() and sorter.installed() else "")
    def enter(self, e):
        text = e.get_text().strip()
        if self.hit: return self.go(self.hit[1])
        if not text: return
        if not sorter.installed(): return self.result.set_text("Nicht erkannt. Die KI kannst du in „Aufräumen“ laden.")
        self.result.set_text(tr("Die KI überlegt …")); want = text.lower().startswith(("ich will", "ich möchte", "i want", "quiero", "mi volas", "volo", "我想", "我要"))
        options = {k: r["titel"] for k, r in recipes().items()} if want else {i: v[0] for i, v in COMMANDS.items()}
        def work():
            try: k = self.ai.choose(text, options)
            except Exception: k = None
            def done():
                if self.closing or e.get_text().strip() != text: return
                if not k: return self.result.set_text(tr("Dazu habe ich nichts Passendes."))
                # KI kann sich irren: erst zeigen, zweites Enter fuehrt aus
                self.hit = (options[k], (lambda: build(k)) if want else self.command(k)[1]); self.result.set_text(tr("Meintest du „%s“?  ⏎") % options[k])
                if not want and k in ("leiser", "lauter", "stumm"): self.go(self.hit[1])
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()
    def go(self, action):
        self.close_all(quit=False)
        def run():
            try: action()
            except Exception as e: notify("Hat nicht geklappt", str(e))
            Gtk.main_quit()
        GLib.timeout_add(150, run)
    def close_all(self, quit=True):
        self.closing = True; Gdk.Display.get_default().get_default_seat().ungrab(); self.hide(); self.ai.stop()
        if quit: Gtk.main_quit()
def main():
    os.makedirs(CONF, exist_ok=True)
    try:   # zweites Win+Leertaste schliesst die offene Uebersicht
        with open(PID) as f: old = int(f.read())
        with open("/proc/%d/cmdline" % old) as f: running = "palette.py" in f.read()
        if running: os.kill(old, signal.SIGTERM); return
    except (OSError, ValueError): pass
    with open(PID, "w") as f: f.write(str(os.getpid()))
    p = Palette(); GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: p.close_all() or False); Gtk.main()
if __name__ == "__main__": main()
