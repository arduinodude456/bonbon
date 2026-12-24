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
buttons = []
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
    busy = True; state["title"] = ("Installiere " if verb == "install" else "Entferne ") + name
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
            label(b, kind, pkg)
        GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()
def label(b, kind, pkg):
    on = installed(kind, pkg); b.set_label("Entfernen" if on else "Installieren")
    c = b.get_style_context(); (c.remove_class if on else c.add_class)("suggested-action")
root = Gtk.Box(orientation=1); search = Gtk.SearchEntry(placeholder_text="Apps suchen …", margin=10); root.add(search)
cats = Gtk.Box(spacing=6, margin_start=10, margin_end=10); root.add(cats)
lst = Gtk.Box(orientation=1, spacing=8, margin=10); rows = []; chosen = {"cat": "Alle"}
for name, kind, pkg, ic, cat, desc in APPS:
    r = Gtk.Box(spacing=14); r.get_style_context().add_class("card"); r.add(icon(ic, 44))
    t = Gtk.Box(orientation=1, valign=3); a = Gtk.Label(xalign=0); a.set_markup("<b>%s</b>" % name); t.add(a)
    t.add(Gtk.Label(label=desc, xalign=0, ellipsize=3)); r.pack_start(t, True, True, 0)
    b = Gtk.Button(valign=3); label(b, kind, pkg); b.connect("clicked", act, kind, pkg, name); r.add(b)
    lst.add(r); rows.append((name + desc, cat, r))
def filt(*_):
    q = search.get_text().lower()
    for t, cat, r in rows: r.set_visible(q in t.lower() and (q != "" or chosen["cat"] in ("Alle", cat)))
def pick(c): chosen["cat"] = c; search.set_text(""); filt()
for c in ["Alle"] + list(dict.fromkeys(a[4] for a in APPS)):
    x = Gtk.Button(label=c); x.connect("clicked", lambda _, c=c: pick(c)); cats.add(x)
search.connect("search-changed", filt)
sc = Gtk.ScrolledWindow(); sc.add(lst); root.pack_start(sc, True, True, 0); root.add(status); root.add(prog)
win.add(root); win.show_all(); Gtk.main()
