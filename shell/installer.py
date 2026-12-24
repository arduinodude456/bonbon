#!/usr/bin/env python3
"""Bonbon Installer"""
import subprocess, json, threading, re
from common import *
win = window("Bonbon installieren", 560, 560)
def disks():
    live = subprocess.run(["findmnt","-nro","SOURCE","/run/live/medium"], capture_output=True, text=True).stdout.strip()
    data = json.loads(subprocess.run(["lsblk","-Jbpo","NAME,SIZE,MODEL,TYPE"], capture_output=True, text=True).stdout)
    for d in data["blockdevices"]:
        names = [d["name"]] + [c["name"] for c in d.get("children", [])]
        if d["type"] == "disk" and int(d["size"]) > 7e9 and live not in names:
            yield d["name"], "%s  –  %.0f GB  (%s)" % (d["model"] or "USB-Stick", int(d["size"])/1e9, d["name"])
box = Gtk.Box(orientation=1, spacing=14, margin=24)
box.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(LOGO, 80, 80)))
box.add(Gtk.Label(label="Stecke jetzt den Ziel-Stick ein und wähle ihn aus.\nAlles darauf wird gelöscht!", justify=2))
combo = Gtk.ComboBoxText(); box.add(combo)
def scan():
    combo.remove_all()
    for n, t in disks(): combo.append(n, t)
    combo.set_active(0)
scan()
user = Gtk.Entry(placeholder_text="Benutzername (klein, z. B. alex)")
pw1 = Gtk.Entry(placeholder_text="Passwort (für sudo)", visibility=False); pw2 = Gtk.Entry(placeholder_text="Passwort wiederholen", visibility=False)
for w in (user, pw1, pw2): box.add(w)
status = Gtk.Label(); prog = Gtk.ProgressBar(); go = Gtk.Button(label="Installieren"); go.get_style_context().add_class("suggested-action")
again = Gtk.Button(label="Neu suchen"); again.connect("clicked", lambda *_: scan())
def start(*_):
    disk = combo.get_active_id()
    name, pw = user.get_text().strip(), pw1.get_text()
    if not re.fullmatch("[a-z][a-z0-9_-]{0,30}", name) or name == "root": return message(win, "Benutzername: nur Kleinbuchstaben, Ziffern, - und _, vorne ein Buchstabe.")
    if len(pw) < 4 or pw != pw2.get_text(): return message(win, "Passwörter müssen gleich sein und mindestens 4 Zeichen haben.")
    if not disk or not confirm(win, "Wirklich alles auf diesem Laufwerk löschen?\n" + combo.get_active_text()): return
    go.set_sensitive(False); again.set_sensitive(False)
    pulse = GLib.timeout_add(150, lambda: prog.pulse() or True)
    def work():
        p = subprocess.Popen(["sudo","-n","/usr/local/bin/bonbon-install",disk,name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        p.stdin.write(pw + "\n"); p.stdin.close()
        with open("/tmp/bonbon-install.log", "w") as log:
            for line in p.stdout:
                log.write(line); log.flush()
                if line.startswith("STEP "): GLib.idle_add(status.set_text, line[5:].strip())
        rc = p.wait()
        def done():
            GLib.source_remove(pulse); prog.set_fraction(1 if rc == 0 else 0); go.set_sensitive(True); again.set_sensitive(True)
            message(win, "Fertig! Ausschalten, Installations-Stick abziehen, neu starten." if rc == 0 else "Fehler. Details: /tmp/bonbon-install.log")
        GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()
go.connect("clicked", start)
for w in (again, go, status, prog): box.add(w)
win.add(box); win.show_all(); Gtk.main()
