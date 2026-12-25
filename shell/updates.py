#!/usr/bin/env python3
"""Bonbon Update-Verwaltung"""
import subprocess, threading, shutil, re, json, urllib.request
from common import *
HELPER = "/usr/local/bin/bonbon-upgrade"
win = window("Update-Verwaltung", 660, 480)
root = Gtk.Box(orientation=1, spacing=8, margin=12)
status = Gtk.Label(xalign=0, wrap=True); root.add(status)
store = Gtk.ListStore(str, str, str)
view = Gtk.TreeView(model=store)
for n, t in enumerate(("Name", "Neue Version", "Quelle")):
    c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=n); c.set_expand(n == 0); c.set_resizable(True); view.append_column(c)
sc = Gtk.ScrolledWindow(); sc.add(view); root.pack_start(sc, True, True, 0)
prog = Gtk.ProgressBar(); root.add(prog)
def out(*c):
    try: return subprocess.run(c, capture_output=True, text=True, timeout=300).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
def pending():
    rows = []; note = ""
    try:
        with open(os.path.join(BASE, "assets", "build")) as f: mine = int(f.read())
    except (OSError, ValueError): mine = 0
    try:
        d = json.load(urllib.request.urlopen("https://api.github.com/repos/arduinodude456/bonbon/releases/latest", timeout=30))
        new = int(d["tag_name"].split("-")[1])
        if new > mine: rows.append(("Bonbon-Oberfläche", "Build %d" % new, "Bonbon"))
    except Exception: note = " (Bonbon-Server nicht erreichbar)"
    for l in out("apt", "list", "--upgradable").splitlines():
        m = re.match(r"([^/]+)/\S+ (\S+)", l)
        if m: rows.append((m[1], m[2], "System"))
    if shutil.which("flatpak"):
        for l in out("flatpak", "remote-ls", "--system", "--updates", "--columns=name,version").splitlines():
            x = l.split("\t")
            if x[0]: rows.append((x[0], x[1] if len(x) > 1 else "", "Flathub"))
    return rows, note
busy = False; reason = []
def run(action, done):
    global busy
    reason.clear(); busy = True; check.set_sensitive(False); apply.set_sensitive(False)
    state = {"pulse": True}
    timer = GLib.timeout_add(120, lambda: (prog.pulse() if state["pulse"] else None) or True)
    def show(f, text):
        state["pulse"] = f is None
        if f is not None: prog.set_fraction(f)
        status.set_text(text + ("" if f is None else "  (%d %%)" % (f * 100)))
    def work():
        rc = 1; log = []; result = None
        try:
            p = subprocess.Popen(["sudo", "-n", HELPER, action], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            buf = b""
            while chunk := os.read(p.stdout.fileno(), 4096):
                *lines, buf = re.split(rb"[\r\n]", buf + chunk)
                for raw in lines:
                    t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw.decode(errors="replace")).strip()
                    if not t: continue
                    log.append(t)
                    if m := re.match(r"(dl|pm)status:[^:]*:([\d.]+):", t):
                        GLib.idle_add(show, float(m[2]) / 100, "Herunterladen" if m[1] == "dl" else "Einrichten")
                    elif t.startswith("PHASE "): GLib.idle_add(show, None, t[6:])
                    elif m := re.search(r"(\d{1,3})\s?%", t): GLib.idle_add(show, min(int(m[1]), 100) / 100, "Lade")
            rc = p.wait()
            if rc:
                bad = [l for l in log if l.startswith(("E:", "sudo:")) or "rror" in l]
                reason.append((bad or log or ["keine Ausgabe (Code %d)" % rc])[-1])
            if action == "check": result = pending()
        except OSError as ex:
            reason.append(str(ex))
        finally:
            with open("/tmp/bonbon-updates.log", "w") as f: f.write("\n".join(log))
            def end():
                global busy
                busy = False; GLib.source_remove(timer); prog.set_fraction(1 if rc == 0 else 0)
                check.set_sensitive(True); done(rc, result)
            GLib.idle_add(end)
    threading.Thread(target=work, daemon=True).start()
def checked(rc, result):
    store.clear(); rows, note = result or ([], "")
    for r in rows: store.append(r)
    apply.set_sensitive(bool(rows))
    if rc: status.set_text("Suche fehlgeschlagen: " + (reason[-1] if reason else "unbekannt"))
    else: status.set_text(("%d Updates verfügbar" % len(rows) if rows else "Alles ist aktuell") + note)
def installed(rc, _):
    if rc == 0:
        store.clear(); status.set_text("Fertig! Bitte 10 Minuten warten und dann neu starten.")
    else:
        apply.set_sensitive(True); status.set_text("Hat nicht geklappt: " + (reason[-1] if reason else "unbekannt"))
def start_check(*_):
    status.set_text("Suche nach Updates …"); run("check", checked)
def start_apply(*_):
    if confirm(win, "Alle Updates installieren?\nDer PC muss dabei am Strom und im Internet bleiben."): run("apply", installed)
bar = Gtk.Box(spacing=8, halign=Gtk.Align.END)
check = button("Aktualisieren", "view-refresh", start_check); apply = button("Alle installieren", "system-software-update", start_apply)
apply.get_style_context().add_class("suggested-action"); bar.add(check); bar.add(apply); root.add(bar)
win.connect("delete-event", lambda *_: busy and (message(win, "Bitte warten, das Update läuft noch.") or True))
win.add(root); win.show_all(); apply.set_sensitive(False); start_check(); Gtk.main()
