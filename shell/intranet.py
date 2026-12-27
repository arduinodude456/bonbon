#!/usr/bin/env python3
"""Intranet: eigenes WLAN mit eigenen Webseiten ueber einen ESP32"""
import os, sys, json, glob, shutil, subprocess, threading, urllib.parse
from common import *
import intranetd, ki

CONF_FILE = os.path.expanduser("~/.config/bonbon/intranet.json")
DATA = os.path.expanduser("~/Intranet")
FIRMWARE = os.path.join(BASE, "esp32", "intranet.bin")
try:
    with open(CONF_FILE) as f: conf = json.load(f)
except (OSError, ValueError): conf = {}
for k, v in (("ap_ssid", "Bonbon-Intranet"), ("ap_pass", ""), ("sta_ssid", ""), ("sta_pass", ""), ("sites", []), ("full_net", False)): conf.setdefault(k, v)
def keep():
    os.makedirs(os.path.dirname(CONF_FILE), exist_ok=True)
    with open(os.open(CONF_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(conf, f)
os.makedirs(DATA, exist_ok=True)
win = window("Intranet", 720, 620)
link = None; web = None; job = None; net_wanted = False
root = Gtk.Box(orientation=1, spacing=8, margin=12)
def line(*ws):
    r = Gtk.Box(spacing=8)
    for w in ws: r.pack_start(w, isinstance(w, Gtk.Entry), isinstance(w, Gtk.Entry), 0)
    root.add(r); return r
def head(t):
    l = Gtk.Label(xalign=0); l.set_markup("<b>%s</b>" % t); root.add(l)
status = Gtk.Label(label="Aus. ESP32 per USB anschließen und starten.", xalign=0, wrap=True)

# ---- Verbindung ----
ports = Gtk.ComboBoxText()
def find_ports(*_):
    ports.remove_all()
    for p in sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")): ports.append(p, p)
    ports.set_active(0)
def proxy_settings(on):
    s = lambda *a: subprocess.run(["gsettings", "set", *a], capture_output=True)
    if on:
        for k in ("http", "https"): s("org.gnome.system.proxy." + k, "host", "127.0.0.1"); s("org.gnome.system.proxy." + k, "port", str(intranetd.PROXY_PORT))
    s("org.gnome.system.proxy", "mode", "manual" if on else "none")
def report(kind, value):
    GLib.idle_add(show, kind, value)
def show(kind, value):
    if kind == "ready": status.set_text("Läuft (%d Baud). Eigenes WLAN: %s" % (value, conf["ap_ssid"])); proxy_settings(True)
    elif kind == "tun": progress.set_text(value)
    elif kind == "status":
        global net_wanted
        up, ip, n = value
        if up and net_wanted and link: net_wanted = False; link.set_tun(True)   # einschalten, sobald das WLAN steht
        status.set_text("WLAN „%s“: %d Geräte verbunden   ·   Internet: %s" % (conf["ap_ssid"], n, "verbunden" if up else "nicht verbunden"))
    elif kind == "scan":
        sta.remove_all()
        for n in dict.fromkeys(value): sta.append_text(n)
        status.set_text("%d WLANs gefunden" % len(value)); sta.popup()
    elif kind == "error": stop(); status.set_text(value)
def read_fields():
    conf.update(ap_ssid=ap.get_text().strip() or "Bonbon-Intranet", ap_pass=appw.get_text(), sta_ssid=sta.get_child().get_text().strip(), sta_pass=stapw.get_text()); keep()
    if 0 < len(conf["ap_pass"]) < 8: message(win, "Das Passwort für dein WLAN braucht mindestens 8 Zeichen (oder leer lassen)."); return False
    return True
def start():
    global link, web
    if not read_fields(): return
    stop()
    if not ports.get_active_id(): find_ports()
    if not ports.get_active_id(): return status.set_text("Kein ESP32 gefunden. USB-Kabel prüfen (es muss ein Datenkabel sein).")
    try: web = intranetd.Web(conf["sites"])
    except OSError as e: return status.set_text("Webserver startet nicht: %s" % e)
    ai = next((s for s in conf["sites"] if s["type"] == "ai"), None)
    if ai and ai["path"] in ki.MODELS and ki.installed(ai["path"]): ki.start(ai["path"])
    status.set_text("Verbinde …"); link = intranetd.Link(ports.get_active_id(), dict(conf), report); link.local = web.site; link.start()
    global net_wanted
    net_wanted = conf["full_net"]
def stop():
    global link, web
    if link:
        link.stop()
        if threading.current_thread() is threading.main_thread(): link.thread.join(3)
        proxy_settings(False); link = None
    if web: web.stop(); web = None
    ki.stop()
    status.set_text("Aus.")
def flash():
    p = ports.get_active_id()
    tool = shutil.which("esptool") or shutil.which("esptool.py")
    if not p: return status.set_text("Kein ESP32 gefunden.")
    if not tool or not os.path.exists(FIRMWARE): return status.set_text("esptool oder Firmware fehlt noch. Nach dem Update kurz warten und neu öffnen.")
    if not confirm(win, "Die Intranet-Firmware auf den ESP32 an %s schreiben? Der bisherige Sketch wird überschrieben." % p): return
    stop(); run_job("Firmware schreiben", [tool, "--chip", "esp32", "-p", p, "-b", "460800", "--no-stub", "write_flash", "0x0", FIRMWARE])
line(Gtk.Label(label="ESP32"), ports, button("Suchen", "view-refresh", find_ports, 18), button("Starten", "media-playback-start", start, 18),
     button("Stoppen", "media-playback-stop", stop, 18), button("Firmware aufspielen", "system-software-install", flash, 18))
root.add(status)

head("Eigenes WLAN")
ap = Gtk.Entry(text=conf["ap_ssid"], placeholder_text="Name"); appw = Gtk.Entry(text=conf["ap_pass"], visibility=False, placeholder_text="Passwort (leer = offen)")
line(ap, appw)
head("Echtes WLAN (für Downloads und Updates)")
sta = Gtk.ComboBoxText.new_with_entry(); sta.get_child().set_text(conf["sta_ssid"]); sta.get_child().set_placeholder_text("Name")
stapw = Gtk.Entry(text=conf["sta_pass"], visibility=False, placeholder_text="Passwort")
line(sta, button("WLANs suchen", "network-wireless", lambda: link.scan() if link else status.set_text("Erst starten, dann suchen."), 18), stapw)

full = Gtk.CheckButton(label="Echtes Internet für den ganzen PC (experimentell, solange Intranet läuft)", active=conf["full_net"])
def toggle_net(c):
    global net_wanted
    conf["full_net"] = c.get_active(); keep(); net_wanted = c.get_active()
    if link and not c.get_active(): link.set_tun(False); progress.set_text("Echtes Internet ist aus.")
full.connect("toggled", toggle_net); root.add(full)

# ---- Seiten ----
head("Seiten")
sites = Gtk.Box(orientation=1, spacing=4)
sc = Gtk.ScrolledWindow(); sc.add(sites); root.pack_start(sc, True, True, 0)
def fill():
    for c in sites.get_children(): c.destroy()
    for s in conf["sites"]:
        r = Gtk.Box(spacing=8); l = Gtk.Label(xalign=0, ellipsize=3)
        l.set_markup("<b>%s</b>  %s" % (GLib.markup_escape_text(s["domain"]), GLib.markup_escape_text(s["path"]))); r.pack_start(l, True, True, 0)
        r.add(button("Ansehen", "web-browser", lambda s=s: preview(s), 16))
        r.add(button("", "edit-delete", lambda s=s: remove(s), 16)); sites.add(r)
    sites.show_all()
def preview(s):
    if not web: return status.set_text("Erst starten.")
    subprocess.Popen(["epiphany-browser", "http://%s/" % s["domain"]])   # laeuft ueber den eigenen Proxy
def remove(s):
    if confirm(win, "%s aus dem Intranet nehmen? (Dateien bleiben erhalten)" % s["domain"]):
        conf["sites"].remove(s); keep(); fill()
        if s["type"] == "ai": ki.stop()
def ask(title, fields):
    d = Gtk.Dialog(title=title, transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
    box = d.get_content_area(); box.set_spacing(6); box.set_border_width(12); es = []
    for t in fields:
        e = Gtk.Entry(placeholder_text=t, activates_default=True, width_chars=44); box.add(e); es.append(e)
    d.show_all(); r = d.run(); v = [e.get_text().strip() for e in es]; d.destroy()
    return v if r == 1 and all(v) else None
def clean(d):
    d = d.lower().split("://")[-1].split("/")[0].split(":")[0]
    return d if d and all(c.isalnum() or c in ".-" for c in d) else None
def add(domain, kind, path):
    conf["sites"][:] = [s for s in conf["sites"] if s["domain"] != domain] + [{"domain": domain, "type": kind, "path": path}]; keep(); fill()
def choose(title, folder):
    d = Gtk.FileChooserDialog(title=title, transient_for=win, action=Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN)
    d.add_buttons("Abbrechen", 0, "Wählen", 1); d.set_current_folder(DATA)
    if not folder:
        f = Gtk.FileFilter(); f.set_name("Wikipedia-Archive (ZIM)"); f.add_pattern("*.zim"); d.add_filter(f)
    r = d.get_filename() if d.run() == 1 else None; d.destroy(); return r
def add_local(kind):
    p = choose("Ordner mit der Website" if kind == "folder" else "ZIM-Datei", kind == "folder")
    if not p: return
    v = ask("Unter welcher Adresse?", ["z. B. www.meineseite.de"])
    if v and clean(v[0]): add(clean(v[0]), kind, p)
def run_job(title, cmd, done=None, direct=False):
    global job
    if job: return status.set_text("Es läuft schon ein Vorgang.")
    env = dict(os.environ)     # direct: eigenes Internet des PCs, nicht ueber den ESP32
    if not direct: env.update(http_proxy="http://127.0.0.1:%d" % intranetd.PROXY_PORT, https_proxy="http://127.0.0.1:%d" % intranetd.PROXY_PORT)
    job = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    def follow(p=job):
        global job
        tail = b""; log = open("/tmp/intranet.log", "wb")
        while chunk := p.stdout.read1(4096):
            log.write(chunk); log.flush()
            tail = (tail + chunk)[-600:]
            last = [x for x in tail.replace(b"\r", b"\n").split(b"\n") if x.strip()]
            if last: GLib.idle_add(progress.set_text, "%s: %s" % (title, last[-1].decode(errors="replace")[-90:]))
        code = p.wait(); job = None; log.close()
        lines = [x.strip() for x in tail.decode(errors="replace").replace("\r", "\n").split("\n") if x.strip()]
        why = lines[-1][-120:] if lines else ""
        def end():
            progress.set_text(title + (": fertig" if code in (0, 8) else ": fehlgeschlagen (%d) %s" % (code, why)))
            if done and code in (0, 8): done()     # 8 = einzelne Unterseiten fehlten
        GLib.idle_add(end)
    threading.Thread(target=follow, daemon=True).start()
def need_net():
    if not link: status.set_text("Erst starten (Downloads laufen über den ESP32)."); return True
def download_site():
    if need_net(): return
    v = ask("Website herunterladen", ["Adresse, z. B. https://example.org/", "Unter welcher Domain soll sie bei dir laufen?"])
    if not v or not clean(v[1]): return
    url = v[0] if "://" in v[0] else "https://" + v[0]
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname: return message(win, "Das ist keine Webadresse.")
    target = os.path.join(DATA, clean(v[1]))
    run_job("Lade " + u.hostname, ["wget", "-r", "-l", "3", "-np", "-nH", "-k", "-E", "-p", "-N", "-P", target, "--", url], lambda: add(clean(v[1]), "folder", target))
def download_zim():
    if need_net(): return
    v = ask("ZIM-Archiv herunterladen (Adressen: library.kiwix.org)", ["Download-Adresse der .zim-Datei", "Domain, z. B. wikipedia.de"])
    if not v or not clean(v[1]): return
    name = os.path.basename(urllib.parse.urlsplit(v[0]).path)
    if not name.endswith(".zim") or not v[0].startswith(("http://", "https://")): return message(win, "Die Adresse muss auf eine .zim-Datei zeigen.")
    target = os.path.join(DATA, name)
    run_job("Lade " + name, ["wget", "-c", "--tries=0", "-O", target, "--", v[0]], lambda: add(clean(v[1]), "zim", target))
def cancel():
    if job: job.terminate()
line(button("Ordner", "folder", lambda: add_local("folder"), 18), button("ZIM-Datei", "package-x-generic", lambda: add_local("zim"), 18),
     button("Website laden", "go-down", download_site, 18), button("Wikipedia/ZIM laden", "accessories-dictionary", download_zim, 18), button("Abbrechen", "process-stop", cancel, 18))
head("KI (ohne Internet nutzbar, Adresse: http://ki.bonbon/)")
models = Gtk.ComboBoxText()
for m in ki.MODELS: models.append(m, m)
models.set_active_id(next((s["path"] for s in conf["sites"] if s["type"] == "ai"), None))
if models.get_active() < 0: models.set_active(0)
def ai_ready(name):
    add("ki.bonbon", "ai", name)
    if web: ki.start(name); status.set_text("KI läuft: http://ki.bonbon/")
    else: status.set_text("KI eingerichtet. Sie startet mit dem Intranet.")
def host_ai():
    name = models.get_active_id()
    if ki.installed(name): return ai_ready(name)
    run_job("Lade KI", [sys.executable, os.path.join(BASE, "shell", "ki.py"), "install", name], lambda: ai_ready(name), direct=True)
def pick(title, pattern):
    d = Gtk.FileChooserDialog(title=title, transient_for=win, action=Gtk.FileChooserAction.OPEN)
    d.add_buttons("Abbrechen", 0, "Wählen", 1)
    f = Gtk.FileFilter(); f.set_name(pattern); f.add_pattern(pattern); d.add_filter(f)
    r = d.get_filename() if d.run() == 1 else None; d.destroy(); return r
def ai_from_file():
    name = models.get_active_id()
    files = [pick("Modelldatei: " + ki.MODELS[name][1], "*.gguf")]
    if files[0] and not ki.server(): files.append(pick("llama.cpp (…-bin-ubuntu-x64.tar.gz)", "*.tar.gz"))
    if all(files): run_job("Übernehme KI", [sys.executable, os.path.join(BASE, "shell", "ki.py"), "take", name, *files], lambda: ai_ready(name), direct=True)
line(models, button("KI hosten", "system-run", host_ai, 18), button("Aus Datei", "drive-removable-media", ai_from_file, 18))
progress = Gtk.Label(xalign=0, ellipsize=3); root.add(progress)
def close(*_):
    if link and not confirm(win, "Intranet beenden? Das WLAN hat danach keine Seiten mehr."): return True
    read_fields(); cancel(); stop(); Gtk.main_quit()
win.connect("delete-event", close)
win.add(root); find_ports(); fill(); win.show_all(); Gtk.main()
