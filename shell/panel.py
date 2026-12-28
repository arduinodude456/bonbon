#!/usr/bin/env python3
"""Leiste, Startmenü und Desktop"""
import time, getpass, signal, threading
import notifications, edge, desklets, dropdown, menufx
from common import *
from i18n import tr
from desktop import Desktop
gi.require_version("Wnck", "3.0")
from gi.repository import Wnck
theme()
scr = Gdk.Screen.get_default()
def run(cmd):
    try: subprocess.Popen(cmd)
    except FileNotFoundError: message(None, tr("Das Programm ist noch nicht installiert."))
LIVE = "boot=live" in open("/proc/cmdline").read()
OWN = {"files": (tr("Dateien"),"system-file-manager",lambda: app("files"),tr("Zubehör")), "store": ("AppStore","softwarecenter",lambda: app("store"),tr("System")),
    "settings": (tr("Einstellungen"),"preferences-system",lambda: app("settings"),tr("System")),
    "web": (tr("Internet"),"web-browser",lambda: run(["bonbon-web"]),tr("Internet")), "write": (tr("Schreiben"),"x-office-document",lambda: run(["abiword"]),tr("Büro")),
    "media": (tr("Videos & Musik"),"multimedia-video-player",lambda: run(["mpv","--player-operation-mode=pseudo-gui"]),tr("Multimedia"))}
OWN["dchat"] = ("DChat","internet-chat",lambda: app("dchat"),tr("Internet"))
OWN["webify"] = ("Webify","text-html",lambda: app("webify"),tr("Internet"))
OWN["intranet"] = ("Intranet","network-server",lambda: app("intranet"),tr("Internet"))
OWN["sorter"] = (tr("Aufräumen"),"folder-saved-search",lambda: app("sorter"),tr("Zubehör"))
OWN["terminal"] = (tr("Terminal"),"utilities-terminal",lambda: app("terminal"),tr("System"))
OWN["updates"] = (tr("Update-Verwaltung"),"system-software-update",lambda: app("updates"),tr("System"))
OWN["tasks"] = (tr("Task-Manager"),"utilities-system-monitor",lambda: app("tasks"),tr("System"))
OWN["welcome"] = ("Einführung","help-about",lambda: app("welcome"),tr("System"))
if LIVE: OWN["installer"] = ("Bonbon installieren","drive-harddisk",lambda: app("installer"),tr("System"))
SKIP = ("bonbon-web", "abiword", "mpv")   # schon unter eigenem Namen dabei
CATS = [(tr("Favoriten"),"starred"),(tr("Alle"),"view-app-grid"),(tr("Internet"),"applications-internet"),(tr("Büro"),"applications-office"),(tr("Multimedia"),"applications-multimedia"),
    (tr("Spiele"),"applications-games"),(tr("Grafik"),"applications-graphics"),(tr("Zubehör"),"applications-accessories"),(tr("System"),"applications-system")]
MAP = {"Network":tr("Internet"),"Office":tr("Büro"),"AudioVideo":tr("Multimedia"),"Game":tr("Spiele"),"Graphics":tr("Grafik"),"Utility":tr("Zubehör"),"System":tr("System"),"Settings":tr("System")}
def apps():
    """id -> (Name, Icon, Start, Kategorie)"""
    out = dict(OWN)
    for a in Gio.AppInfo.get_all():
        i = a.get_id() or ""
        if not a.should_show() or any(x in i.lower() for x in SKIP): continue
        cats = (a.get_categories() or "").split(";") if hasattr(a, "get_categories") else []
        cat = next((MAP[c] for c in cats if c in MAP), tr("Zubehör"))
        out[i] = (a.get_display_name(), a.get_icon(), lambda a=a: a.launch([], None), cat)
    def tracked(i, cb): return lambda: (edge.used(i), cb())
    return {i: (n, ic, tracked(i, cb), cat) for i, (n, ic, cb, cat) in out.items()}
def img(ic, size):
    if isinstance(ic, str): return icon(ic, size)
    i = Gtk.Image.new_from_gicon(ic, 5) if ic else icon("application-x-executable"); i.set_pixel_size(size); return i
def context(event, entries, parent=None):
    m = Gtk.Menu()
    for text, cb in entries:
        it = Gtk.MenuItem(label=text); it.connect("activate", lambda _, cb=cb: cb()); m.append(it)
    if parent is not None:
        parent.holding = True
        def done(*_): parent.holding = False
        m.connect("deactivate", done)
    m.show_all(); m.popup_at_pointer(event); context.keep = m
def toggle_list(key, i):
    l = list(load()[key]); l.remove(i) if i in l else l.append(i); save(**{key: l}); GLib.idle_add(rebuild)
def move(i, d):
    l = list(load()["pinned"]); a = l.index(i); b = max(0, min(len(l)-1, a+d)); l[a], l[b] = l[b], l[a]; save(pinned=l); GLib.idle_add(rebuild)
def right(widget, entries, parent=None):
    def press(_, e):
        if e.button == 3: context(e, entries(), parent); return True
    widget.connect("button-press-event", press)
def entries_for(i):
    c = load()
    return [((tr("Von der Leiste lösen") if i in c["pinned"] else tr("An die Leiste heften")), lambda: toggle_list("pinned", i)),
            ((tr("Vom Desktop entfernen") if i in c["desktop"] else tr("Auf den Desktop legen")), lambda: toggle_list("desktop", i)),
            ((tr("Aus Favoriten entfernen") if i in c["favorites"] else tr("Zu den Favoriten")), lambda: toggle_list("favorites", i))]
def win(cls, hint):
    o = Gtk.Window(); o.set_decorated(False); o.set_type_hint(hint); o.get_style_context().add_class(cls); return o
desk = win("desktop", Gdk.WindowTypeHint.DESKTOP); bar = win("panel", Gdk.WindowTypeHint.DOCK); menu = win("menu", Gdk.WindowTypeHint.POPUP_MENU)
menu.set_keep_above(True); menu.holding = False
# ---- Startmenü ----
state = {"cat": tr("Favoriten")}
outer = Gtk.Box(orientation=1, spacing=8, margin=10)
head = Gtk.Box(spacing=12)
who = Gtk.Box(spacing=8); who.add(icon("avatar-default", 32)); who.add(Gtk.Label(label=getpass.getuser().capitalize())); head.add(who)
search = Gtk.SearchEntry(placeholder_text=tr("Apps suchen …")); head.pack_start(search, True, True, 0); outer.add(head)
mid = Gtk.Box(spacing=8); catbox = Gtk.Box(orientation=1, spacing=2); catbox.set_size_request(160, -1); mid.add(catbox)
mid.add(Gtk.Separator(orientation=1))
lst = Gtk.Box(orientation=1, spacing=2); sc = Gtk.ScrolledWindow(hexpand=True, vexpand=True); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sc.add(lst); mid.pack_start(sc, True, True, 0)
outer.pack_start(mid, True, True, 0)
def power(cmd, text):
    menu.hide()
    if confirm(None, text): run(cmd)
foot = Gtk.Box(homogeneous=True, spacing=4)
for t, ic, cmd, q in [(tr("Abmelden"),"system-log-out",["pkill","bonbonwm"],tr("Abmelden?")), (tr("Standby"),"system-suspend",["systemctl","suspend"],tr("In den Standby gehen?")),
        ("Neustart","system-reboot",["systemctl","reboot"],tr("Jetzt neu starten?")), (tr("Aus"),"system-shutdown",["systemctl","poweroff"],tr("Jetzt ausschalten?"))]:
    foot.add(button(t, ic, lambda c=cmd, q=q: power(c, q), 22))
outer.add(foot); fx = menufx.Fx(menu, outer)
def fill(*_):
    for c in lst.get_children(): c.destroy()
    q = search.get_text().lower(); all_ = apps(); fav = load()["favorites"]
    ids = sorted(all_, key=lambda i: all_[i][0].lower())
    if not q and state["cat"] == tr("Favoriten"): ids = [i for i in fav if i in all_]
    for i in ids:
        n, ic, cb, cat = all_[i]
        if q:
            if q not in n.lower(): continue
        elif state["cat"] not in (tr("Alle"), tr("Favoriten"), cat): continue
        b = button(n, img(ic, 30), lambda cb=cb: (menu.hide(), cb())); right(b, lambda i=i: entries_for(i), menu); lst.add(b)
    lst.show_all()
catbuttons = {}
def pick(c):
    state["cat"] = c
    if search.get_text(): search.set_text("")
    for n, b in catbuttons.items():
        (b.get_style_context().add_class if n == c else b.get_style_context().remove_class)("sel")
    fill()
for c, ic in CATS:
    b = button(c, ic, lambda c=c: pick(c), 20); b.connect("enter-notify-event", lambda _, e, c=c: pick(c)); catbuttons[c] = b; catbox.add(b)
search.connect("search-changed", fill)
def first(*_):
    if lst.get_children(): lst.get_children()[0].clicked()
search.connect("activate", first)
def place_menu():
    c = load(); H = scr.get_height(); P = c["panel_size"]
    h = min(520, H - P - 12); menu.set_size_request(520, h); menu.resize(520, h); menu.move(6, P+4 if c["panel_top"] else H-P-h-4)
closed_at = [0.0]
menu.connect("hide", lambda *_: closed_at.__setitem__(0, time.monotonic()))
def toggle():
    if menu.get_visible(): menu.hide(); return
    if time.monotonic() - closed_at[0] < 0.3: return    # gerade erst durch denselben Klick geschlossen
    place_menu(); search.set_text(""); fx.prepare(load()["menu_fx"]); menu.show_all(); pick(tr("Favoriten")); menu.present(); search.grab_focus(); fx.start()
menu.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (menu.hide() or True))
def lost(*_):
    def later():
        if not menu.holding and not menu.is_active(): menu.hide()
    GLib.timeout_add(200, later)
menu.connect("focus-out-event", lost)
# ---- Leiste und Desktop ----
ws = Wnck.Screen.get_default(); tasks = None; clock = None
night_state = [None]
def tick():
    c = load(); state_now = is_night(c)
    if state_now != night_state[0]:
        if night_state[0] is not None: apply_screen(c)
        night_state[0] = state_now
    if clock:
        c = load(); f = "%H:%M:%S" if c["clock_seconds"] else "%H:%M"
        clock.set_text(time.strftime(f + ("  ·  %d.%m." if c["show_date"] else "")))
    return True
def refresh(*_):
    if desklets.busy[0]: return
    for c in tasks.get_children(): c.destroy()
    for w in ws.get_windows():
        if w.is_skip_tasklist(): continue
        def click(w=w):
            t = Gtk.get_current_event_time()
            if w == ws.get_active_window() and not w.is_minimized(): w.minimize()
            else: w.activate(t)
        name = w.get_name()
        b = button(name if len(name) < 20 else name[:18] + "…", Gtk.Image.new_from_pixbuf(w.get_mini_icon()), click)
        if w == ws.get_active_window(): b.get_style_context().add_class("active")
        right(b, lambda w=w: [(tr("Maximieren"), w.maximize), (tr("Minimieren"), w.minimize), (tr("Schließen"), lambda: w.close(Gtk.get_current_event_time()))])
        def on_panel(x, y):
            P = load()["panel_size"]; return y < P if load()["panel_top"] else y > scr.get_height() - P
        desklets.draggable(b, w, on_panel, refresh)
        tasks.add(b)
    tasks.show_all()
def icon_menu(e, d, i):
    if len(d.sel) > 1:
        def remove():
            save(desktop=[x for x in load()["desktop"] if x not in d.sel]); GLib.idle_add(rebuild)
        context(e, [("%d Elemente öffnen" % len(d.sel), lambda: [d.items[k][1]() for k in d.sel]), (tr("Vom Desktop entfernen"), remove)])
    else: context(e, [(tr("Öffnen"), d.items[i][1])] + entries_for(i))
def desk_menu(e, d):
    context(e, [(tr("Symbole anordnen"), d.arrange), (tr("Alle auswählen"), lambda: d.select(d.items)),
        ("Symbole einstellen …", lambda: run([sys.executable, os.path.join(BASE,"shell","settings.py"), "Desktop"])),
        (tr("Hintergrund ändern …"), lambda: run([sys.executable, os.path.join(BASE,"shell","settings.py"), "Hintergrund"]))])
# ---- Kalender und Schnellregler ----
pop = {"win": None, "name": "", "closed": 0.0}
def close_popup(*_):
    if pop["win"] and not menu.holding:
        pop["win"].destroy(); pop["win"] = None; pop["closed"] = time.monotonic()
def popup(name, build):
    same = pop["name"] == name
    if pop["win"]:
        close_popup()
        if same: return
    elif same and time.monotonic() - pop["closed"] < 0.3: return
    w = win("calendar", Gdk.WindowTypeHint.POPUP_MENU); w.set_keep_above(True)
    box = Gtk.Box(orientation=1, spacing=8, margin=12); build(box); w.add(box)
    w.connect("key-press-event", lambda _, e: e.keyval == Gdk.KEY_Escape and (close_popup() or True))
    w.connect("focus-out-event", close_popup)
    box.show_all(); size = w.get_preferred_size()[1]; P = load()["panel_size"]
    cw, ch = max(size.width, 300), size.height
    w.set_size_request(cw, ch); w.move(scr.get_width() - cw - 6, P + 4 if load()["panel_top"] else scr.get_height() - P - ch - 4)
    pop["win"] = w; pop["name"] = name; w.show_all(); w.present()
def calendar(box):
    box.add(Gtk.Label(label=time.strftime("%A, %d. %B %Y"))); box.add(Gtk.Calendar())
def output(*c):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.TimeoutExpired): return ""
def slider(box, ic, name, lo, value, cb):
    r = Gtk.Box(spacing=10); r.get_style_context().add_class("row-slider")
    pic = icon(ic, 22); pic.set_tooltip_text(name)
    s = Gtk.Scale.new_with_range(0, lo, 100, 5); s.set_draw_value(False); s.set_value(value); s.get_accessible().set_name(name)
    num = Gtk.Label(label="%d %%" % value, xalign=1, width_chars=5)
    def changed(s): v = int(s.get_value()); num.set_text("%d %%" % v); cb(v)
    s.connect("value-changed", changed)
    r.add(pic); r.pack_start(s, True, True, 0); r.add(num); box.add(r)
    return pic
def tile(ic, title, state, on, cls=Gtk.ToggleButton):
    b = cls(); b.get_style_context().add_class("tile")
    v = Gtk.Box(orientation=1, spacing=3); pic = icon(ic, 24); sub = Gtk.Label(label=state)
    sub.get_style_context().add_class("sub")
    for w in (pic, Gtk.Label(label=title), sub): v.add(w)
    b.add(v)
    if cls is Gtk.ToggleButton: b.set_active(on)
    return b, pic, sub
def quick(box):
    box.get_style_context().add_class("quick"); box.set_spacing(10)
    tiles = Gtk.Box(spacing=8, homogeneous=True); box.add(tiles)
    radio = output("nmcli", "radio", "wifi")
    if radio:
        wifi, _, wsub = tile("network-wireless-symbolic", "WLAN", tr("An") if radio == "enabled" else tr("Aus"), radio == "enabled")
        def set_wifi(b):
            wsub.set_text(tr("An") if b.get_active() else tr("Aus")); output("nmcli", "radio", "wifi", "on" if b.get_active() else "off")
        wifi.connect("toggled", set_wifi); tiles.add(wifi)
    v = output("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@").split()
    sound = len(v) > 1
    if sound:
        muted = "[MUTED]" in v
        mute, mpic, msub = tile("audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic", tr("Ton"), tr("Stumm") if muted else tr("An"), not muted)
        tiles.add(mute)
    modes = {"off": tr("Aus"), "on": tr("An"), "auto": tr("20–7 Uhr")}
    night, _, nsub = tile("weather-clear-night-symbolic", tr("Nachtlicht"), modes[load()["night"]], False, Gtk.Button)
    night.set_tooltip_text(tr("Klicken wechselt: Aus, An, abends"))
    def mark():
        c = night.get_style_context(); (c.remove_class if load()["night"] == "off" else c.add_class)("on")
    def next_night(_):
        keys = list(modes); m = keys[(keys.index(load()["night"]) + 1) % 3]
        save(night=m); nsub.set_text(modes[m]); mark(); apply_screen()
    night.connect("clicked", next_night); mark(); tiles.add(night)
    card = Gtk.Box(orientation=1, spacing=4); card.get_style_context().add_class("sliders"); box.add(card)
    if sound:
        vpic = slider(card, "audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic", tr("Lautstärke"), 0, round(float(v[1]) * 100),
            lambda x: output("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%d%%" % x))
        def set_mute(b):
            off = not b.get_active(); ic = "audio-volume-muted-symbolic" if off else "audio-volume-high-symbolic"
            msub.set_text(tr("Stumm") if off else tr("An"))
            for pic in (mpic, vpic): pic.set_from_icon_name(ic, Gtk.IconSize.DIALOG)
            output("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if off else "0")
        mute.connect("toggled", set_mute)
    else: card.add(Gtk.Label(label=tr("Kein Lautsprecher gefunden")))
    hw = output("brightnessctl", "-m").split(",")
    if len(hw) > 3 and hw[1] == "backlight":
        slider(card, "display-brightness-symbolic", tr("Helligkeit"), 5, int(hw[3].rstrip("%")), lambda x: output("brightnessctl", "set", "%d%%" % x))
    else:   # PC-Monitor: per Farbkurve abdunkeln
        def dim(x): save(brightness=x); apply_screen()
        slider(card, "display-brightness-symbolic", tr("Helligkeit"), 30, load()["brightness"], dim)
    foot = Gtk.Box(spacing=8, homogeneous=True); box.add(foot)
    def shot(): close_popup(); GLib.timeout_add(300, lambda: run([sys.executable, os.path.join(BASE, "shell", "screenshot.py"), "area"]))
    foot.add(button(tr("Bildschirmfoto"), "applets-screenshooter", shot, 18))
    foot.add(button(tr("Einstellungen"), "preferences-system", lambda: (close_popup(), app("settings")), 18))
    for b in foot.get_children(): b.get_child().set_halign(Gtk.Align.CENTER)
effect = [None, None]   # laufender Effekt, Prozess
def sync_effects(kind):
    if kind == effect[0] and (effect[1] is None or effect[1].poll() is None): return
    if effect[1]: effect[1].terminate()
    effect[:] = [kind, subprocess.Popen([sys.executable, os.path.join(BASE, "shell", "effects.py"), kind]) if kind != "off" else None]
def rebuild():
    global tasks, clock
    sync_effects(load()["effect"])
    c = load(); W, H = scr.get_width(), scr.get_height(); P = c["panel_size"]; ic_size = P - 16; all_ = apps()
    for o in (bar, desk):
        for ch in o.get_children(): ch.destroy()
    colors()
    desk.set_size_request(W, H); desk.resize(W, H); desk.move(0, 0)
    css = "window.desktop { background: url('%s') center / cover; }" % c["wallpaper"].replace("\\", "").replace("'", "\\'") if c["wallpaper"] and os.path.isfile(c["wallpaper"]) else ""
    wall.load_from_data(css.encode())
    items = {}
    for i in (["installer"] if LIVE else []) + c["desktop"]:
        if i in all_:
            n, ic, cb, _ = all_[i]; items[i] = (n, img(ic, c["icon_size"]), cb)
    d = Desktop(items, (W, H - P), P if c["panel_top"] else 0, icon_menu, desk_menu, c["icon_size"], c["icons_right"], c["icons_grid"]); desk.add(d); desk.show_all(); desklets.attach(d.fixed)
    bar.set_size_request(W, P); bar.resize(W, P); bar.move(0, 0 if c["panel_top"] else H-P)
    row = Gtk.Box(spacing=4, margin_start=4, margin_end=8)
    lg = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, ic_size+2, ic_size+2))
    start = button(tr("Menü") if c["menu_label"] else "", lg, toggle); row.add(start)
    row.add(notifications.bell())
    for i in c["pinned"]:
        if i not in all_: continue
        n, ic, cb, _ = all_[i]; b = button("", img(ic, ic_size), cb); b.set_tooltip_text(n)
        right(b, lambda i=i: [(tr("Nach links"), lambda: move(i, -1)), (tr("Nach rechts"), lambda: move(i, 1))] + entries_for(i)); row.add(b)
    row.add(Gtk.Separator(orientation=1, margin=8))
    tasks = Gtk.Box(spacing=3); row.pack_start(tasks, True, True, 0)
    clock = Gtk.Label(); cb = Gtk.Button(); cb.add(clock); cb.set_tooltip_text(tr("Kalender"))
    cb.connect("clicked", lambda *_: popup("calendar", calendar)); row.pack_end(cb, False, False, 0)
    qb = button("", "audio-volume-high", lambda: popup("quick", quick), 20); qb.get_accessible().set_name("Schnellregler"); row.pack_end(qb, False, False, 0)
    ev = Gtk.EventBox(); ev.add(row)
    right(ev, lambda: [(tr("Task-Manager"), lambda: app("tasks")), (tr("Leiste bearbeiten …"), lambda: run([sys.executable, os.path.join(BASE,"shell","settings.py"), "Leiste"])),
        ("Leiste nach %s" % ("unten" if load()["panel_top"] else "oben"), lambda: (save(panel_top=not load()["panel_top"]), GLib.idle_add(rebuild)))])
    bar.add(ev); bar.show_all(); tick(); refresh(); menu.hide()
    return False
if not load()["migrated"]:   # neue Update-Verwaltung einmalig auf den Desktop legen
    save(desktop=load()["desktop"] + ["updates"], migrated=1)
if load()["migrated"] < 2:
    save(desktop=load()["desktop"] + ["webify"], migrated=2)
if load()["migrated"] < 3:
    save(desktop=load()["desktop"] + ["intranet"], migrated=3)
wall = Gtk.CssProvider(); Gtk.StyleContext.add_provider_for_screen(scr, wall, 700)
rebuild()
drop = dropdown.Drop()
ws.connect("window-closed", desklets.forget)
for sig in ("window-opened", "window-closed", "active-window-changed"): ws.connect(sig, refresh)
os.makedirs(CONF, exist_ok=True)
mon = Gio.File.new_for_path(CONF).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
pending = []
def changed(_, f, other, ev):
    if any(x and x.get_basename() == "settings.json" for x in (f, other)) and not pending:
        def go(): pending.clear(); rebuild(); return False
        pending.append(GLib.timeout_add(250, go))
mon.connect("changed", changed)
# USB-Sticks & Co. automatisch einhaengen und oeffnen
drives = Gio.VolumeMonitor.get()
def mounted(v, res):
    try: v.mount_finish(res)
    except GLib.Error: return
    m = v.get_mount()
    if m and m.get_root().get_path(): subprocess.Popen([sys.executable, os.path.join(BASE, "shell", "files.py"), m.get_root().get_path()])
def plugged(_, v):
    if v.can_mount() and v.should_automount() and not v.get_mount(): v.mount(Gio.MountMountFlags.NONE, None, None, mounted)
drives.connect("volume-added", plugged)
scr.connect("size-changed", lambda *_: rebuild())
GLib.timeout_add_seconds(1, tick)
def super_key():
    close_popup(); toggle(); return True
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, super_key)
notifications.start()
edge.start(apps, img, slider, output, ws)
def check_updates():
    def work():
        n = sum("/" in l for l in output_long("apt", "list", "--upgradable").splitlines())
        if n: GLib.idle_add(lambda: notify("Updates verfügbar", "%d Pakete – in der Update-Verwaltung installieren." % n, "system-software-update"))
    threading.Thread(target=work, daemon=True).start()
def output_long(*c):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
if not LIVE: GLib.timeout_add_seconds(60, check_updates)
if not load()["welcomed"]: app("welcome")
Gtk.main()
