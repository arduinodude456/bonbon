#!/usr/bin/env python3
"""Bonbon AppStore"""
import subprocess, shutil, threading
from common import *
HELPER = "/usr/local/bin/bonbon-pkg"
# Name, Art, Paket, Icon, Beschreibung
APPS = [
 ("Minecraft Launcher","flatpak","io.mrarm.mcpelauncher","applications-games","Minecraft Bedrock (Google-Play-Konto mit Minecraft nötig)"),
 ("Firefox","flatpak","org.mozilla.firefox","firefox","Webbrowser"),
 ("LibreOffice Writer","apt","libreoffice-writer","libreoffice-writer","Großes Schreibprogramm"),
 ("Tabellen","apt","gnumeric","libreoffice-calc","Leichte Tabellenkalkulation"),
 ("VLC","apt","vlc","vlc","Spielt fast jedes Video"),
 ("GIMP","apt","gimp","gimp","Bilder bearbeiten"),
 ("Taschenrechner","apt","galculator","accessories-calculator","Rechnen"),
 ("Bildbetrachter","apt","gpicview","multimedia-photo-viewer","Fotos ansehen"),
 ("PDF-Leser","apt","evince","evince","PDFs lesen"),
 ("SuperTux","apt","supertux","supertux","Jump-and-Run"),
]
win = window("AppStore", 720, 500)
def installed(kind, pkg):
    cmd = ["flatpak","info",pkg] if kind == "flatpak" else ["dpkg-query","-W","-f=${Status}",pkg]
    if not shutil.which(cmd[0]): return False
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0 and (kind == "flatpak" or "install ok installed" in r.stdout)
status = Gtk.Label(label="Wähle eine App aus.", xalign=0, margin=8)
prog = Gtk.ProgressBar(margin=8); busy = False
buttons = []
def act(b, kind, pkg, name):
    global busy
    if busy: return
    verb = "remove" if installed(kind, pkg) else "install"
    if verb == "remove" and not confirm(win, name + " entfernen?"): return
    busy = True; status.set_text(("Installiere " if verb == "install" else "Entferne ") + name + " …")
    pulse = GLib.timeout_add(100, lambda: prog.pulse() or True)
    def work():
        r = subprocess.run(["sudo","-n",HELPER,verb,kind,pkg], capture_output=True, text=True)
        def done():
            global busy
            busy = False; GLib.source_remove(pulse); prog.set_fraction(0)
            status.set_text("Fertig!" if r.returncode == 0 else "Hat nicht geklappt. Ist das Internet verbunden?")
            label(b, kind, pkg)
        GLib.idle_add(done)
    threading.Thread(target=work, daemon=True).start()
def label(b, kind, pkg):
    on = installed(kind, pkg); b.set_label("Entfernen" if on else "Installieren")
    c = b.get_style_context(); (c.remove_class if on else c.add_class)("suggested-action")
root = Gtk.Box(orientation=1); search = Gtk.SearchEntry(placeholder_text="Apps suchen …", margin=10); root.add(search)
lst = Gtk.Box(orientation=1, spacing=8, margin=10); rows = []
for name, kind, pkg, ic, desc in APPS:
    r = Gtk.Box(spacing=14); r.get_style_context().add_class("card"); r.add(icon(ic, 44))
    t = Gtk.Box(orientation=1, valign=3); a = Gtk.Label(xalign=0); a.set_markup("<b>%s</b>" % name); t.add(a)
    t.add(Gtk.Label(label=desc, xalign=0, ellipsize=3)); r.pack_start(t, True, True, 0)
    b = Gtk.Button(valign=3); label(b, kind, pkg); b.connect("clicked", act, kind, pkg, name); r.add(b)
    lst.add(r); rows.append((name + desc, r))
search.connect("search-changed", lambda e: [r.set_visible(e.get_text().lower() in t.lower()) for t, r in rows])
sc = Gtk.ScrolledWindow(); sc.add(lst); root.pack_start(sc, True, True, 0); root.add(status); root.add(prog)
win.add(root); win.show_all(); Gtk.main()
