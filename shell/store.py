#!/usr/bin/env python3
"""Bonbon AppStore"""
import subprocess, shutil, threading, re
from common import *
HELPER = "/usr/local/bin/bonbon-pkg"
with open(os.path.join(BASE, "session", "apps.tsv")) as f:
    APPS = [l.rstrip("\n").split("|") for l in f if l.strip()]
win = window("AppStore", 720, 500)
def installed(kind, pkg):
    cmd = ["flatpak","info",pkg] if kind == "flatpak" else ["dpkg-query","-W","-f=${Status}",pkg]
    if not shutil.which(cmd[0]): return False
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0 and (kind == "flatpak" or "install ok installed" in r.stdout)
status = Gtk.Label(label="Wähle eine App aus.", xalign=0, margin=8)
prog = Gtk.ProgressBar(margin=8); busy = False; state = {}
def follow(out):
    """Ausgabe von apt/flatpak lesen und Fortschritt anzeigen"""
    buf = b""; log = []
    while True:
        chunk = os.read(out.fileno(), 4096)
        if not chunk: break
        *lines, buf = re.split(rb"[\r\n]", buf + chunk)
        for raw in lines + ([buf] if b"%" in buf else []):
            t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw.decode(errors="replace")).strip()
            if not t: continue
            log.append(t)
            m = re.match(r"(dl|pm)status:[^:]*:([\d.]+):", t)
            if m:
                pct = float(m[2]); down = m[1] == "dl"
                GLib.idle_add(show, (pct if down else 100 + pct) / 200, "Herunterladen" if down else "Einrichten")
            elif t.startswith("PHASE "): GLib.idle_add(show, None, t[6:])
            elif (m := re.search(r"(\d{1,3})\s?%", t)):
                part = re.search(r"(\d+)/(\d+)", t)
                GLib.idle_add(show, min(int(m[1]), 100) / 100, "Teil %s von %s" % part.groups() if part else "Lade")
    return log
def show(fraction, text):
    state["pulse"] = fraction is None
    if fraction is not None: prog.set_fraction(fraction)
    status.set_text(state["title"] + " – " + text + ("" if fraction is None else "  (%d %%)" % (fraction * 100)))
def act(b, kind, pkg, name):
    global busy
    if busy: return
    verb = "remove" if installed(kind, pkg) else "install"
    if verb == "remove" and not confirm(win, name + " entfernen?"): return
    busy = True; bar.set_reveal_child(True); b.set_sensitive(False); state["title"] = ("Installiere " if verb == "install" else "Entferne ") + name
    state["pulse"] = True; prog.set_fraction(0); status.set_text(state["title"] + " …")
    pulse = GLib.timeout_add(120, lambda: (prog.pulse() if state["pulse"] else None) or True)
    def work():
        r = subprocess.Popen(["sudo","-n",HELPER,verb,kind,pkg], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = follow(r.stdout); rc = r.wait()
        with open("/tmp/bonbon-store.log", "w") as f: f.write("\n".join(log))
        def done():
            global busy
            busy = False; GLib.source_remove(pulse); prog.set_fraction(1 if rc == 0 else 0)
            status.set_text(name + (" ist fertig!" if rc == 0 else ": Hat nicht geklappt. Details in /tmp/bonbon-store.log"))
            refresh_button()
        GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()
def refresh_button():
    name, kind, pkg = current[:3]
    on = installed(kind, pkg); main.set_label("Deinstallieren" if on else "Installieren"); main.set_sensitive(not busy)
    c = main.get_style_context(); (c.add_class if on else c.remove_class)("remove")
def cls(w, name): w.get_style_context().add_class(name); return w
def text(t, style=None, **kw):
    l = Gtk.Label(label=t, xalign=0, **kw); return cls(l, style) if style else l
def go(page):
    if page != "detail": state["back"] = page
    stack.set_visible_child_name(page)
def details(a):
    global current
    current = a; name, kind, pkg, ic, cat, desc = a
    big.set_from_icon_name(ic, Gtk.IconSize.DIALOG); big.set_pixel_size(96)
    title.set_text(name); sub.set_text(cat + (" · Flathub" if kind == "flatpak" else "")); about.set_text(desc)
    refresh_button(); go("detail")
def clickable(child, a, style):
    b = cls(Gtk.Button(relief=2), style); b.add(child); b.connect("clicked", lambda _: details(a)); return b
def tile(a):
    v = Gtk.Box(orientation=1, spacing=6); v.add(icon(a[3], 64))
    v.add(text(a[0], max_width_chars=11, width_chars=11, wrap=True, lines=2, ellipsize=3))
    v.add(text(a[4], "dim")); return clickable(v, a, "tile")
def row(a):
    h = Gtk.Box(spacing=14); h.add(icon(a[3], 48)); t = Gtk.Box(orientation=1, valign=3)
    t.add(text(a[0])); t.add(text(a[5], "dim", ellipsize=3)); h.pack_start(t, True, True, 0); return clickable(h, a, "tile")
def scrolled(child, horizontal=False):
    sc = Gtk.ScrolledWindow(); sc.add(child)
    sc.set_policy(Gtk.PolicyType.AUTOMATIC if horizontal else Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER if horizontal else Gtk.PolicyType.AUTOMATIC)
    return sc
def shelves(games):
    page = Gtk.Box(orientation=1, spacing=6, margin=14)
    hero = cls(Gtk.Box(orientation=1, spacing=4), "hero")
    hero.add(text("Spielzeit!" if games else "Entdecke neue Apps", "big"))
    hero.add(text("Spiele für Bonbon" if games else "Alles kostenlos installieren")); page.add(hero)
    for cat in dict.fromkeys(a[4] for a in APPS):
        if (cat == "Spiele") != games: continue
        page.add(text("Beliebte Spiele" if games else cat, "section"))
        line = Gtk.Box(spacing=8)
        for a in APPS:
            if a[4] == cat: line.add(tile(a))
        page.add(scrolled(line, True))
    return scrolled(page)
STYLE = b"""
window.store { background:#ffffff; color:#202124; }
.store entry { background:#eef1f6; border:none; border-radius:28px; padding:10px 18px; transition:200ms ease; }
.store entry:focus { background:#e2e8f0; }
.store button.tile { background:transparent; border:none; border-radius:16px; padding:10px; margin:0; transition:200ms ease; }
.store button.tile:hover { background:#f1f3f4; }
.store button.tile:active { background:#dadce0; }
.store .dim { color:#5f6368; font-size:9pt; }
.store .section { font-size:14pt; font-weight:bold; margin-top:12px; }
.store .big { font-size:18pt; font-weight:bold; }
.store .hero { background:linear-gradient(120deg,#01875f,#1a73e8); color:white; border-radius:20px; padding:22px; }
.store .hero label { color:white; }
.store button.install { background:#01875f; color:white; border:none; border-radius:10px; padding:9px; transition:200ms ease; }
.store button.install:hover { background:#056449; }
.store button.install.remove { background:white; color:#01875f; border:1px solid #dadce0; }
.store .nav { background:#f0f4f9; padding:6px; }
.store .nav button { background:transparent; border:none; border-radius:16px; transition:250ms ease; }
.store .nav button:checked { background:#c2e7d9; margin:0; }
.store progressbar progress { background:#01875f; }
"""
prov = Gtk.CssProvider(); prov.load_from_data(STYLE)
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 700)
cls(win, "store"); current = None; state["back"] = "apps"
root = Gtk.Box(orientation=1); search = Gtk.SearchEntry(placeholder_text="Nach Apps und Spielen suchen", margin=12); root.add(search)
stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=260)
stack.add_named(shelves(True), "games"); stack.add_named(shelves(False), "apps")
results = Gtk.Box(orientation=1, spacing=4, margin=10); stack.add_named(scrolled(results), "search")
det = Gtk.Box(orientation=1, spacing=14, margin=20)
back = cls(Gtk.Button(label="← Zurück", halign=1), "tile"); back.connect("clicked", lambda _: go(state["back"])); det.add(back)
head = Gtk.Box(spacing=20); big = Gtk.Image(); head.add(big); names = Gtk.Box(orientation=1, valign=3)
title = text("", "big"); sub = text("", "dim"); names.add(title); names.add(sub); head.add(names); det.add(head)
main = cls(Gtk.Button(), "install"); main.connect("clicked", lambda b: act(b, current[1], current[2], current[0])); det.add(main)
det.add(text("Über diese App", "section")); about = text("", wrap=True); det.add(about)
stack.add_named(scrolled(det), "detail"); root.pack_start(stack, True, True, 0)
bar = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP, transition_duration=250)
info = Gtk.Box(orientation=1); info.add(status); info.add(prog); bar.add(info); root.add(bar)
nav = cls(Gtk.Box(homogeneous=True, spacing=8), "nav"); tabs = {}
def tab(b, page):
    if b.get_active(): search.set_text(""); go(page)
first = None
for page, name in (("games", "Spiele"), ("apps", "Apps")):
    tabs[page] = Gtk.RadioButton.new_with_label_from_widget(first, name); first = first or tabs[page]
    tabs[page].set_mode(False); nav.add(tabs[page])
tabs["apps"].set_active(True)
for page, b in tabs.items():
    b.connect("toggled", tab, page); b.connect("clicked", tab, page)
root.add(nav)
def find(*_):
    q = search.get_text().lower()
    if not q:
        if stack.get_visible_child_name() == "search": go("games" if tabs["games"].get_active() else "apps")
        return
    for c in results.get_children(): c.destroy()
    hits = [a for a in APPS if q in (a[0] + a[5]).lower()]
    for a in hits: results.add(row(a))
    if not hits: results.add(text("Keine Treffer."))
    results.show_all(); go("search")
search.connect("search-changed", find)
win.add(root); win.show_all(); stack.set_visible_child_name("apps"); Gtk.main()
