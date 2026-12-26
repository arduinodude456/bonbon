"""Schwebende Leiste am rechten Rand (laeuft im Prozess der Leiste)"""
import json, os, time
from common import *
from i18n import tr
HOME = os.path.expanduser("~"); RECENT = os.path.join(CONF, "recent.json")
CSS = b"""
window.edge { background:transparent; }
.edge .body { background:rgba(251,244,248,0.97); border:2px solid #f3c4da; border-radius:24px; padding:12px; }
.edge button { padding:6px; border-radius:14px; }
.edge .head { font-weight:bold; margin-top:6px; }
"""
def recent():
    try:
        with open(RECENT) as f: return json.load(f)
    except (OSError, ValueError): return []
def used(i):
    """App-Start merken (eigene Datei, damit die Leiste nicht neu aufgebaut wird)"""
    os.makedirs(CONF, exist_ok=True)
    with open(RECENT, "w") as f: json.dump(([i] + [x for x in recent() if x != i])[:8], f)
def start(apps, img, slider, output, wnck):
    state = {"win": None, "since": None, "left": None}
    css = Gtk.CssProvider(); css.load_from_data(recolor(CSS.decode(), load()["palette"]).encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 750)
    def close():
        if state["win"]: state["win"].destroy(); state["win"] = None
    def act(cb):
        def run(): close(); cb()
        return run
    def small(ic, tip, cb, size=28):
        b = Gtk.Button(); b.add(ic if not isinstance(ic, str) else icon(ic, size)); b.set_tooltip_text(tip)
        b.get_accessible().set_name(tip); b.connect("clicked", lambda *_: act(cb)()); return b
    def section(box, title, buttons):
        if not buttons: return
        l = Gtk.Label(label=title, xalign=0); l.get_style_context().add_class("head"); box.add(l)
        g = Gtk.Grid(column_spacing=4, row_spacing=4)
        for n, b in enumerate(buttons): g.attach(b, n % 4, n // 4, 1, 1)
        box.add(g)
    def show():
        box = Gtk.Box(orientation=1, spacing=6); box.get_style_context().add_class("body")
        all_ = apps()
        section(box, tr("Offen"), [small(Gtk.Image.new_from_pixbuf(w.get_icon()), w.get_name(), lambda w=w: w.activate(Gtk.get_current_event_time()))
            for w in wnck.get_windows() if not w.is_skip_tasklist()])
        section(box, tr("Zuletzt benutzt"), [small(img(all_[i][1], 28), all_[i][0], all_[i][2]) for i in recent() if i in all_])
        places = [("user-home", tr("Persönlich"), HOME)] + [(ic, n, os.path.join(HOME, n)) for ic, n in (("folder-documents", "Dokumente"),
            ("folder-download", "Downloads"), ("folder-pictures", "Bilder"), ("folder-music", "Musik")) if os.path.isdir(os.path.join(HOME, n))]
        places += [("drive-removable-media", m.get_name(), m.get_root().get_path()) for m in Gio.VolumeMonitor.get().get_mounts() if m.get_root().get_path()]
        places.append(("user-trash", tr("Papierkorb"), os.path.join(HOME, ".local/share/Trash/files")))
        def folder(p): os.makedirs(p, exist_ok=True); subprocess.Popen([sys.executable, os.path.join(BASE, "shell", "files.py"), p])
        section(box, tr("Orte"), [small(ic, tr(n), lambda p=p: folder(p)) for ic, n, p in places])
        section(box, tr("Funktionen"), [small("applets-screenshooter", tr("Bildschirmfoto"), lambda: GLib.timeout_add(250, lambda: subprocess.Popen(
                [sys.executable, os.path.join(BASE, "shell", "screenshot.py"), "area"]) and False)),
            small("preferences-system", tr("Einstellungen"), lambda: app("settings")),
            small("system-suspend", tr("Standby"), lambda: confirm(None, tr("In den Standby gehen?")) and subprocess.Popen(["systemctl", "suspend"]))])
        v = output("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@").split()
        if len(v) > 1:
            slider(box, "audio-volume-high-symbolic", tr("Lautstärke"), 0, round(float(v[1]) * 100),
                lambda x: output("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%d%%" % x))
        w = Gtk.Window(type=Gtk.WindowType.POPUP); w.get_style_context().add_class("edge")
        visual = w.get_screen().get_rgba_visual()
        if visual: w.set_visual(visual)
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sc.set_propagate_natural_height(True)
        s = Gdk.Screen.get_default(); c = load(); W, H, P = s.get_width(), s.get_height(), c["panel_size"]
        sc.set_max_content_height(H - P - 24); sc.add(box); w.add(sc); sc.show_all()
        size = w.get_preferred_size()[1]; width = max(size.width, 250)
        w.resize(width, size.height); w.move(W - width - 8, (P if c["panel_top"] else 0) + (H - P - size.height) // 2); w.show_all(); state["win"] = w
    def poll():
        if not load()["edge"]: close(); return True
        display = Gdk.Display.get_default(); root = Gdk.Screen.get_default().get_root_window()
        _, x, y, mask = root.get_device_position(display.get_default_seat().get_pointer())
        down = mask & (Gdk.ModifierType.BUTTON1_MASK | Gdk.ModifierType.BUTTON3_MASK)
        now = time.monotonic(); W = Gdk.Screen.get_default().get_width(); w = state["win"]
        if not w:
            # kurz am Rand bleiben; nicht beim Ziehen von Fenstern oder Rollbalken
            if x >= W - 2 and not down:
                state["since"] = state["since"] or now
                if now - state["since"] >= 0.25: show(); state["since"] = state["left"] = None
            else: state["since"] = None
        else:
            wx, wy = w.get_position(); ww, wh = w.get_size()
            if x >= wx - 30 and wy - 30 <= y <= wy + wh + 30 or down: state["left"] = None
            else:
                state["left"] = state["left"] or now
                if now - state["left"] >= 0.4: close()
        return True
    GLib.timeout_add(100, poll)
