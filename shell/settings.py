#!/usr/bin/env python3
"""Bonbon Einstellungen"""
import shutil, platform, threading, time, grp
from common import *
from i18n import tr, LANGS
from dropdown import WIDGETS, NEWS
import glass
win = glass.window(tr("Einstellungen"), 880, 620); cfg = load()
def sh(*c, t=20):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=t).stdout.strip()
    except Exception: return ""
def ok(*c, t=60):
    try: return subprocess.run(c, capture_output=True, timeout=t).returncode == 0
    except Exception: return False
def background(work, done):
    def f():
        r = work(); GLib.idle_add(lambda: done(r) and False)
    threading.Thread(target=f, daemon=True).start()
stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
def page(name):
    b = Gtk.Box(orientation=1, spacing=10, margin=20); b.set_halign(Gtk.Align.CENTER); b.set_size_request(600, -1); s = Gtk.ScrolledWindow(); s.add(b); stack.add_titled(s, name, name)
    l = Gtk.Label(xalign=0); l.set_markup("<big><b>%s</b></big>" % GLib.markup_escape_text(name)); b.add(l); return b
def row(p, text, w):
    r = Gtk.Box(spacing=20); r.get_style_context().add_class("card"); r.pack_start(Gtk.Label(label=text, xalign=0), True, True, 0); w.set_valign(3); r.add(w); p.add(r); return w
def switch(p, text, value, cb):
    s = Gtk.Switch(active=value); s.connect("notify::active", lambda s, _: cb(s.get_active())); return row(p, text, s)
def slider(p, text, lo, hi, step, value, cb):
    s = Gtk.Scale.new_with_range(0, lo, hi, step); s.set_value(value); s.set_size_request(240, -1); s.connect("value-changed", lambda s: cb(s.get_value())); return row(p, text, s)
def choice(p, text, items, active, cb):
    c = Gtk.ComboBoxText()
    for i, t in items: c.append(str(i), t)
    c.set_active_id(str(active)); c.connect("changed", lambda c: c.get_active_id() is not None and cb(c.get_active_id())); return row(p, text, c)
def put(**kw): save(**kw); apply_input()
def clear(box):
    for c in box.get_children(): c.destroy()
def label(t): return Gtk.Label(label=t, xalign=0, wrap=True)
# Seiten werden erst beim ersten Oeffnen gebaut: keine Wartezeit auf Bluetooth, Ton usw. beim Start
builders = {}
def lazy(name):
    def register(f): builders[name] = (page(name), f); return f
    return register
def build(name):
    if name in builders:
        box, f = builders.pop(name); f(box); stack.get_child_by_name(name).show_all()
@lazy(tr("Bildschirm"))
def seite0(p):
    def invert(on):
        os.makedirs(CONF, exist_ok=True); f = CONF + "/no-invert"
        if on and os.path.exists(f): os.remove(f)
        elif not on: open(f, "w").close()
        sh("bonbon-invert")
    switch(p, tr("Farben umkehren"), not os.path.exists(CONF + "/no-invert"), invert)
    out, modes, cur = None, [], None
    for line in sh("xrandr").splitlines():
        if " connected" in line:
            if out: break
            out = line.split()[0]
        elif out and line.startswith("   "):
            m = line.split()[0]; modes.append((m, m.replace("x", " × ")))
            if "*" in line: cur = m
    if out: choice(p, tr("Auflösung"), modes, cur, lambda m: (sh("xrandr", "--output", out, "--mode", m), sh("bonbon-invert")))
    if shutil.which("brightnessctl") and os.path.isdir("/sys/class/backlight") and os.listdir("/sys/class/backlight"):
        info = sh("brightnessctl", "-m").split(",")
        slider(p, tr("Helligkeit"), 5, 100, 5, int(info[3].rstrip("%")) if len(info) > 3 else 100, lambda v: sh("brightnessctl", "set", "%d%%" % v))
    # Farben
@lazy(tr("Farben"))
def seite1(p):
    for n in PALETTES:
        sw = Gtk.Label(); sw.set_markup('<span size="x-large" foreground="%s">⬤</span>' % recolor("#e83e8c", n))
        p.add(button(n, sw, lambda n=n: (set_palette(n), glass.style())))
    p.add(label("Offene Fenster anderer Apps übernehmen die Farbe nach dem nächsten Start."))
    # Hintergrund
@lazy(tr("Hintergrund"))
def seite2(p):
    fc = Gtk.FileChooserButton(title=tr("Bild wählen")); ff = Gtk.FileFilter(); ff.add_pixbuf_formats(); fc.set_filter(ff); fc.set_size_request(240, -1)
    if cfg["wallpaper"]: fc.set_filename(cfg["wallpaper"])
    fc.connect("file-set", lambda f: save(wallpaper=f.get_filename())); row(p, tr("Eigenes Bild"), fc)
    p.add(button("Bonbon-Verlauf verwenden", "edit-undo", lambda: save(wallpaper="")))
    # Leiste
@lazy(tr("Leiste"))
def seite3(p):
    choice(p, tr("Position"), [(0, tr("Unten")), (1, tr("Oben"))], int(cfg["panel_top"]), lambda v: save(panel_top=v == "1"))
    choice(p, tr("Größe"), [(36, tr("Klein")), (44, tr("Normal")), (56, tr("Groß"))], cfg["panel_size"], lambda v: save(panel_size=int(v)))
    switch(p, tr("Text „Menü“ anzeigen"), cfg["menu_label"], lambda v: save(menu_label=v))
    switch(p, tr("Datum anzeigen"), cfg["show_date"], lambda v: save(show_date=v))
    switch(p, tr("Randleiste rechts"), cfg["edge"], lambda v: save(edge=v))
    switch(p, tr("Sekunden anzeigen"), cfg["clock_seconds"], lambda v: save(clock_seconds=v))
    p.add(label("Angeheftete Apps (weitere: Rechtsklick auf eine App im Menü)"))
    pins = Gtk.Box(orientation=1, spacing=4); p.add(pins)
    NAMES = {"files": tr("Dateien"), "store": "AppStore", "settings": tr("Einstellungen"), "web": tr("Internet"), "write": tr("Schreiben"), "media": tr("Videos & Musik"), "dchat": "DChat"}
    def title(i):
        if i in NAMES: return NAMES[i]
        a = next((a for a in Gio.AppInfo.get_all() if a.get_id() == i), None); return a.get_display_name() if a else i
    def show_pins():
        clear(pins); l = load()["pinned"]
        def change(new): save(pinned=new); show_pins()
        for n, i in enumerate(l):
            r = Gtk.Box(spacing=4); r.pack_start(label(title(i)), True, True, 0)
            for ic, new in (("go-up-symbolic", l[:max(n-1,0)] + [i] + [x for x in l[max(n-1,0):] if x != i]), ("go-down-symbolic", l[:n] + l[n+1:n+2] + [i] + l[n+2:]), ("list-remove-symbolic", l[:n] + l[n+1:])):
                r.add(button("", ic, lambda new=new: change(new), 16))
            pins.add(r)
        rest = [i for i in NAMES if i not in l]
        if rest: choice(pins, tr("App hinzufügen"), [(i, NAMES[i]) for i in rest], None, lambda i: GLib.idle_add(lambda: change(l + [i]) and False))
        pins.show_all()
    show_pins()
    # WLAN
@lazy("WLAN")
def seite4(p):
    switch(p, tr("WLAN eingeschaltet"), sh("nmcli", "radio", "wifi") == "enabled", lambda v: sh("nmcli", "radio", "wifi", "on" if v else "off"))
    nets = choice(p, tr("Netzwerk"), [], None, lambda v: None)
    pw = row(p, "Passwort", Gtk.Entry(visibility=False)); wst = label("")
    def scan():
        wst.set_text(tr("Suche …"))
        def done(out):
            nets.remove_all(); seen = set()
            for line in out.splitlines():
                active, signal, name = (line.split(":", 2) + ["", ""])[:3]; name = name.replace("\\:", ":")
                if name and name not in seen:
                    seen.add(name); nets.append(name, "%s  (%s %%)%s" % (name, signal, "  ✓ verbunden" if active == "yes" else ""))
            nets.set_active(0); wst.set_text("" if seen else "Kein WLAN gefunden.")
        background(lambda: sh("nmcli", "-t", "-f", "ACTIVE,SIGNAL,SSID", "dev", "wifi", "list", "--rescan", "yes"), done)
    def connect():
        n = nets.get_active_id()
        if not n: return
        cmd = ["nmcli", "dev", "wifi", "connect", n] + (["password", pw.get_text()] if pw.get_text() else [])
        wst.set_text("Verbinde …"); background(lambda: ok(*cmd), lambda r: wst.set_text("Verbunden!" if r else "Verbindung fehlgeschlagen. Passwort prüfen."))
    for t, ic, cb in [(tr("Verbinden"),"network-wireless",connect), ("Neu suchen","view-refresh",scan), (tr("Netzwerk vergessen"),"edit-delete",lambda: nets.get_active_id() and (sh("nmcli","connection","delete","id",nets.get_active_id()), scan()))]:
        p.add(button(t, ic, cb))
    p.add(wst); scan()
    # Bluetooth
@lazy("Bluetooth")
def seite5(p):
    if shutil.which("bluetoothctl") and sh("bluetoothctl", "list", t=5):
        switch(p, "Bluetooth eingeschaltet", "Powered: yes" in sh("bluetoothctl", "show", t=5), lambda v: sh("bluetoothctl", "power", "on" if v else "off"))
        devs = choice(p, "Gerät", [], None, lambda v: None); bst = label("")
        def bscan():
            bst.set_text("Suche 10 Sekunden …")
            def done(out):
                devs.remove_all()
                for l in out.splitlines():
                    x = l.split(" ", 2)
                    if len(x) == 3 and x[0] == "Device": devs.append(x[1], x[2])
                devs.set_active(0); bst.set_text("")
            background(lambda: (sh("bluetoothctl", "--timeout", "10", "scan", "on"), sh("bluetoothctl", "devices"))[1], done)
        def bdo(cmds):
            m = devs.get_active_id()
            if m: bst.set_text(tr("Bitte warten …")); background(lambda: all([ok("bluetoothctl", c, m, t=30) for c in cmds]), lambda r: bst.set_text(tr("Fertig!") if r else "Hat nicht geklappt."))
        for t, ic, cb in [("Suchen","view-refresh",bscan), ("Koppeln und verbinden","bluetooth",lambda: bdo(["pair","trust","connect"])), (tr("Entfernen"),"edit-delete",lambda: bdo(["remove"]))]:
            p.add(button(t, ic, cb))
        p.add(bst)
    else: p.add(label("Kein Bluetooth-Adapter gefunden."))
    # Ton
@lazy(tr("Ton"))
def seite6(p):
    def volume(target):
        x = sh("wpctl", "get-volume", target).split()
        return (round(float(x[1]) * 100), "[MUTED]" in x) if len(x) > 1 else None
    for target, name in (("@DEFAULT_AUDIO_SINK@", tr("Lautsprecher")), ("@DEFAULT_AUDIO_SOURCE@", tr("Mikrofon"))):
        v = volume(target)
        if not v: p.add(label(name + ": nicht gefunden")); continue
        slider(p, name, 0, 100, 5, v[0], lambda x, t=target: sh("wpctl", "set-volume", t, "%d%%" % x))
        switch(p, name + " stumm", v[1], lambda x, t=target: sh("wpctl", "set-mute", t, "1" if x else "0"))
    sinks, inside, default = [], False, None
    for l in sh("wpctl", "status").splitlines():
        if "Sinks:" in l: inside = True; continue
        if inside:
            x = l.replace("│", "").strip()
            if not x: break
            star = x.startswith("*"); x = x.lstrip("* "); i, _, n = x.partition(". ")
            if i.isdigit():
                sinks.append((i, n.split(" [")[0]))
                if star: default = i
    if sinks: choice(p, "Ausgabegerät", sinks, default, lambda i: sh("wpctl", "set-default", i))
    # Tastatur, Maus
@lazy(tr("Tastatur"))
def seite7(p):
    choice(p, tr("Sprache"), [("de",tr("Deutsch")), ("us","Englisch (US)"), ("gb","Englisch (UK)"), ("fr","Französisch"), ("ch","Schweiz"), ("at","Österreich")], cfg["layout"], lambda v: put(layout=v))
    slider(p, "Verzögerung vor Wiederholung (ms)", 200, 1000, 50, cfg["repeat_delay"], lambda v: put(repeat_delay=v))
    slider(p, "Wiederholungen pro Sekunde", 10, 60, 5, cfg["repeat_rate"], lambda v: put(repeat_rate=v))
    p.add(Gtk.Entry(placeholder_text="Hier testen …"))
@lazy(tr("Maus & Touchpad"))
def seite8(p):
    slider(p, tr("Zeigergeschwindigkeit"), -1, 1, 0.1, cfg["mouse_speed"], lambda v: put(mouse_speed=round(v, 1)))
    switch(p, tr("Linkshänder"), cfg["lefty"], lambda v: put(lefty=v))
    switch(p, tr("Natürliches Scrollen"), cfg["natural_scroll"], lambda v: put(natural_scroll=v))
    switch(p, tr("Tippen zum Klicken"), cfg["tap"], lambda v: put(tap=v))
@lazy(tr("Energie"))
def seite9(p):
    choice(p, tr("Bildschirm ausschalten"), [(0,tr("Nie")), (5,"Nach 5 Minuten"), (10,"Nach 10 Minuten"), (30,"Nach 30 Minuten")], cfg["blank"], lambda v: put(blank=int(v)))
    for b in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
        if b.startswith("BAT"): p.add(label("Akku: %s %%" % sh("cat", "/sys/class/power_supply/%s/capacity" % b)))
@lazy(tr("Datum & Uhrzeit"))
def seite10(p):
    now = label(""); p.add(now)
    GLib.timeout_add_seconds(1, lambda: (time.tzset(), now.set_text(time.strftime("%d.%m.%Y  %H:%M:%S")))[1] is None)
    zones = ["Europe/Berlin","Europe/Vienna","Europe/Zurich","Europe/London","America/New_York","Asia/Tokyo","UTC"]
    choice(p, tr("Zeitzone"), [(z, z) for z in zones], os.path.realpath("/etc/localtime").split("zoneinfo/")[-1], lambda z: sh("timedatectl", "set-timezone", z))
    switch(p, tr("Zeit automatisch aus dem Internet"), sh("timedatectl", "show", "-p", "NTP", "--value") == "yes", lambda v: sh("timedatectl", "set-ntp", "true" if v else "false"))
@lazy(tr("Speicher"))
def seite11(p):
    st = shutil.disk_usage("/"); bar = Gtk.ProgressBar(fraction=st.used/st.total, show_text=True, text="%.1f von %.1f GB belegt" % (st.used/1e9, st.total/1e9)); p.add(bar)
    def empty():
        if confirm(win, tr("Papierkorb endgültig leeren?")): message(win, "Geleert." if ok("gio", "trash", "--empty") else "Hat nicht geklappt.")
    p.add(button(tr("Papierkorb leeren"), "user-trash", empty))
    p.add(button("Apps verwalten", "softwarecenter", lambda: app("store")))
@lazy(tr("Benutzer"))
def seite12(p):
    me = os.environ.get("USER") or os.getlogin()
    def members(g):
        try: return grp.getgrnam(g).gr_mem
        except KeyError: return []
    def form(title, fields):
        d = Gtk.Dialog(title=title, transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
        box = d.get_content_area(); box.set_spacing(6); box.set_border_width(12); es = []
        for text, secret in fields:
            e = Gtk.Entry(placeholder_text=text, visibility=not secret, activates_default=True, width_chars=30); box.add(e); es.append(e)
        admin = Gtk.CheckButton(label="Administrator")
        if title == "Neuer Benutzer": box.add(admin)
        d.show_all(); r = d.run(); v = [e.get_text() for e in es] + [admin.get_active()]; d.destroy()
        return v if r == 1 and all(v[:-1]) else None
    def manage(adminpw, args, newpw=""):
        r = subprocess.run(["sudo", "-S", "-k", "-p", "", "/usr/local/bin/bonbon-users", *args], input=adminpw + "\n" + newpw + "\n", capture_output=True, text=True, timeout=120)
        if r.returncode: message(win, r.stdout.strip() or "Falsches Passwort oder du bist kein Administrator.")
        users_page()
    def add():
        v = form("Neuer Benutzer", [("Name (kleingeschrieben)", False), ("Passwort für den neuen Benutzer", True), ("Dein Passwort", True)])
        if v: manage(v[2], ["add", v[0], "1" if v[3] else "0"], v[1])
    def change(n):
        v = form("Passwort für " + n, [(tr("Neues Passwort"), True), ("Dein Passwort (Administrator)" if n != me else "Dein bisheriges Passwort", True)])
        if not v: return
        if n != me or me in members("bonbonadmin"): return manage(v[1], ["passwd", n], v[0])
        r = subprocess.run(["passwd"], input="%s\n%s\n%s\n" % (v[1], v[0], v[0]), capture_output=True, text=True, timeout=30)
        message(win, "Passwort geändert." if r.returncode == 0 else "Hat nicht geklappt (Passwort falsch oder zu einfach).")
    def toggle(n, on):
        v = form("Administratorrechte für " + n, [("Dein Passwort", True)])
        if v: manage(v[0], ["admin", n, "1" if on else "0"])
    def delete(n):
        if not confirm(win, "%s samt allen Dateien löschen?" % n): return
        v = form(n + " löschen", [("Dein Passwort", True)])
        if v: manage(v[0], ["del", n])
    userbox = Gtk.Box(orientation=1, spacing=8); p.add(userbox)
    def users_page():
        clear(userbox)
        if not os.path.exists("/var/lib/bonbon-system-2"):
            userbox.add(label("Wird noch eingerichtet (braucht Internet). Danach einmal neu starten."))
        elif "boot=live" in open("/proc/cmdline").read():
            userbox.add(label("Benutzer gibt es erst auf dem installierten System."))
        else:
            for n in members("bonbonuser"):
                adm = n in members("bonbonadmin"); box = Gtk.Box(spacing=6)
                box.add(button("Passwort", "dialog-password", lambda n=n: change(n), 18))
                box.add(button("Kein Admin" if adm else "Zum Admin", "security-high", lambda n=n, a=adm: toggle(n, not a), 18))
                if n != me: box.add(button(tr("Löschen"), "user-trash", lambda n=n: delete(n), 18))
                row(userbox, n + (" (Administrator)" if adm else ""), box)
            userbox.add(button("Neuer Benutzer", "list-add", add))
        userbox.show_all()
    users_page()
@lazy(tr("Info"))
def seite13(p):
    p.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 96, 96)))
    cpu = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?")
    ram = int(open("/proc/meminfo").readline().split()[1]) / 1048576
    p.add(label("Bonbon 0.13.2\nLinux %s\nProzessor: %s\nArbeitsspeicher: %.1f GB" % (platform.release(), cpu, ram)))
    ust = label("")
    def update():
        ust.set_text("Lade Update (nur wenige KB) …")
        background(lambda: ok("sudo", "-n", "/usr/local/bin/bonbon-update", t=300), lambda r: ust.set_text("Fertig! Wirkt nach einem Neustart." if r else "Hat nicht geklappt. Internet verbunden?"))
    p.add(button(tr("Nach Updates suchen"), "system-software-update", update)); p.add(ust)
@lazy(tr("Sprache"))
def seite14(p):
    choice(p, tr("Sprache"), LANGS, cfg["lang"], lambda v: save(lang=v))
    p.add(label(tr("Wirkt nach dem nächsten Anmelden.")))
@lazy(tr("Effekte"))
def seite15(p):
    choice(p, tr("Effekte"), [("off", tr("Aus")), ("snow", tr("Schnee")), ("rain", tr("Regen")), ("leaves", tr("Herbstlaub")), ("bubbles", tr("Seifenblasen"))], cfg["effect"], lambda v: save(effect=v))
    p.add(label(tr("Schnee: Fenster schütteln oder mit der Maus wegschieben. Strg halten sammelt einen Schneeball, loslassen wirft ihn. Drei Bälle übereinander werden ein Schneemann.")))
    p.add(label(tr("Regen: Der Mauszeiger ist ein Regenschirm. Seifenblasen zerplatzen bei Berührung. Effekte brauchen Rechenleistung.")))
@lazy(tr("Startmenü"))
def seite16(p):
    choice(p, tr("Effekte"), [("standard", tr("Standard")), ("cyber", "Cyber"), ("anime", "Anime")], cfg["menu_fx"], lambda v: save(menu_fx=v))
    p.add(label(tr("Wirkt beim nächsten Öffnen des Startmenüs.")))
@lazy("Dropdown")
def seite17(p):
    p.add(label(tr("Vom oberen Bildschirmrand nach unten ziehen oder dort mit dem Mausrad scrollen. Esc oder ein Klick ins Leere schließt.")))
    switch(p, tr("Dropdown einschalten"), cfg["dropdown"], lambda v: save(dropdown=v))
    for key, title in WIDGETS:
        switch(p, tr(title), key in cfg["widgets"], lambda v, key=key: save(widgets=[k for k, _ in WIDGETS if (v if k == key else k in load()["widgets"])]))
    for name, key, hint in ((tr("Ort für das Wetter"), "city", "Berlin"), (tr("Adresse der Nachrichten (RSS)"), "feed", NEWS)):
        entry = Gtk.Entry(text=cfg[key], placeholder_text=hint, width_chars=28); entry.connect("changed", lambda e, key=key: save(**{key: e.get_text()})); row(p, name, entry)
    p.add(label(tr("Wetter kommt von open-meteo.com, der eingetragene Ort wird dorthin gesendet.")))
@lazy("Desktop")
def desktop_page(p):
    def side(v):   # neue Seite: Symbole neu anordnen
        try: os.remove(os.path.join(CONF, "desktop.json"))
        except OSError: pass
        save(icons_right=v == "1")
    choice(p, "Symbolgröße", [(32, "Klein"), (48, "Normal"), (64, "Groß"), (96, "Riesig")], cfg["icon_size"], lambda v: save(icon_size=int(v)))
    choice(p, "Anordnung", [(0, "Links"), (1, "Rechts")], int(cfg["icons_right"]), side)
    switch(p, "Am Raster ausrichten", cfg["icons_grid"], lambda v: save(icons_grid=v))
# ---- Uebersicht wie bei Mint: Gruppen mit Symbolen, Suche, Zurueck ----
GROUPS = [
    (tr("Sprache"), [(tr("Sprache"), "preferences-desktop-locale", "language idioma lingvo lingua 语言")]),
    (tr("Erscheinungsbild"), [(tr("Hintergrund"), "preferences-desktop-wallpaper", "bild wallpaper"), ("Desktop", "user-desktop", "symbole icons größe raster"), (tr("Farben"), "preferences-desktop-theme", "palette design thema"),
        (tr("Leiste"), "preferences-desktop", "panel menü uhr apps"), (tr("Startmenü"), "view-app-grid", "menü effekte cyber anime"), (tr("Effekte"), "weather-snow", "schnee regen snow rain"), ("Dropdown", "view-grid-symbolic", "widgets wetter news uhr kalender")]),
    (tr("Hardware"), [(tr("Bildschirm"), "preferences-desktop-display", "auflösung helligkeit umkehren monitor"), (tr("Ton"), "preferences-desktop-sound", "audio lautstärke mikrofon"),
        (tr("Tastatur"), "preferences-desktop-keyboard", "sprache layout"), (tr("Maus & Touchpad"), "preferences-desktop-mouse", "zeiger scrollen"),
        (tr("Energie"), "preferences-system-power", "akku standby"), (tr("Speicher"), "drive-harddisk", "festplatte papierkorb")]),
    (tr("Netzwerk"), [("WLAN", "preferences-system-network", "wifi internet"), ("Bluetooth", "preferences-system-bluetooth", "kopfhörer koppeln")]),
    (tr("System"), [(tr("Benutzer"), "system-users", "konto passwort admin"), (tr("Datum & Uhrzeit"), "preferences-system-time", "zeitzone"),
        (tr("Info"), "help-about", "version update")])]
home = Gtk.Box(orientation=1, spacing=14, margin=18); overview = Gtk.ScrolledWindow(); overview.add(home); stack.add_named(overview, "home")
groups = []
for heading, entries in GROUPS:
    sec = Gtk.Box(orientation=1, spacing=6); sec.get_style_context().add_class("card")
    l = Gtk.Label(xalign=0); l.set_markup("<b>%s</b>" % heading); sec.add(l)
    flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=4, max_children_per_line=6, column_spacing=4, row_spacing=4)
    items = []
    for name, ic, words in entries:
        b = button(name, ic, lambda n=name: go(n), 48, vertical=True); b.get_style_context().add_class("category")
        flow.add(b); items.append((b.get_parent(), (name + " " + words).lower()))
    sec.add(flow); home.add(sec); groups.append((sec, items))
none = label(tr("Nichts gefunden.")); home.add(none)
back = button(tr("Alle Einstellungen"), "go-previous-symbolic", lambda: go("home"), 16)
search = Gtk.SearchEntry(placeholder_text=tr("Einstellungen suchen …"), width_chars=26)
top = Gtk.Box(spacing=8, margin=10); top.pack_start(back, False, False, 0); top.pack_end(search, False, False, 0)
def go(name):
    build(name); stack.set_visible_child_name(name); back.set_visible(name != "home"); search.set_visible(name == "home")
    title_ = tr("Einstellungen") if name == "home" else name; win.set_title(title_); win.heading.set_text(title_)
    if name == "home": search.set_text(""); search.grab_focus()
def find(*_):
    q = search.get_text().lower().strip(); found = []
    for sec, items in groups:
        hits = [c for c, words in items if q in words]
        for c, words in items: c.set_visible(q in words)
        sec.set_visible(bool(hits)); found += hits
    none.set_visible(not found); return found
def first(*_):
    hits = find()
    if hits and search.get_text(): hits[0].get_child().clicked()
def key(_, e):
    if e.keyval == Gdk.KEY_Escape and stack.get_visible_child_name() != "home": go("home"); return True
search.connect("search-changed", find); search.connect("activate", first); win.connect("key-press-event", key)
root = Gtk.Box(orientation=1, margin_bottom=16); root.add(win.header); root.add(top); root.add(Gtk.Separator()); root.pack_start(stack, True, True, 0); win.add(root); win.show_all(); none.hide(); glass.redraw_all(win)
go(sys.argv[1] if len(sys.argv) > 1 and stack.get_child_by_name(sys.argv[1]) else "home")
Gtk.main()
