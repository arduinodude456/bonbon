#!/usr/bin/env python3
"""Aufräumen: lose Dateien mit einer kleinen lokalen KI sortieren, mit Rückgängig"""
import json, time, shutil, tarfile, hashlib, threading, urllib.request
from common import *
from i18n import tr
HOME = os.path.expanduser("~"); KI = os.path.join(CONF, "ki"); LOG = os.path.join(CONF, "sorter.json")
LLAMA = "b12774"; SERVER = os.path.join(KI, "llama-" + LLAMA, "llama-server"); MODEL = os.path.join(KI, "modell.gguf")
FILES = [("https://github.com/ggml-org/llama.cpp/releases/download/%s/llama-%s-bin-ubuntu-x64.tar.gz" % (LLAMA, LLAMA), os.path.join(KI, "llama.tar.gz"),
          "ab5837cca2317cfb7ecb5f85b550934e7355cd9df74cdde6e106581457034dbb"),
         ("https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf", MODEL, None)]
PORT = 8791
SOURCES = ("", "Downloads", "Dokumente")   # nur lose Dateien hier, Ordner bleiben unberührt
TYPES = {"Bilder": "jpg jpeg png gif webp bmp svg heic", "Videos": "mp4 mkv avi mov webm", "Musik": "mp3 wav ogg flac m4a opus",
         "Downloads/Archive": "zip tar gz xz 7z rar", "Downloads/Programme": "deb appimage iso exe apk bin img",
         "Dokumente/Programmierung": "py ino c cpp h lua js sh html css json java jar patch"}
DOCS = "txt md pdf odt doc docx rtf abw ods xls xlsx csv odp ppt pptx".split()
TOPICS = ["Schule", "Arbeit", "Finanzen", "Privat", "Anleitungen", "Sonstiges"]
def excerpt(path, ext):
    try:
        if ext in ("txt", "md", "csv"):
            with open(path, errors="ignore") as f: return f.read(600)
        if ext == "pdf" and shutil.which("pdftotext"):
            return subprocess.run(["pdftotext", "-l", "1", path, "-"], capture_output=True, text=True, errors="ignore", timeout=15).stdout[:600]
    except (OSError, subprocess.TimeoutExpired): pass
    return ""
def ask(name, text):
    """Thema waehlen; die Grammatik erlaubt nur die festen Ordnernamen"""
    body = {"temperature": 0, "max_tokens": 8, "grammar": "root ::= " + " | ".join('"%s"' % t for t in TOPICS), "messages": [
        {"role": "system", "content": "Ordne die Datei einem Ordner zu: " + ", ".join(TOPICS) + ". Antworte nur mit dem Ordnernamen. Im Zweifel Sonstiges."},
        {"role": "user", "content": "Dateiname: %s\nInhalt: %s" % (name, text)}]}
    r = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % PORT, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=120) as a: t = json.load(a)["choices"][0]["message"]["content"].strip()
    return t if t in TOPICS else "Sonstiges"
def loose():
    for d in SOURCES:
        p = os.path.join(HOME, d)
        if not os.path.isdir(p) or os.path.islink(p): continue
        for e in sorted(os.scandir(p), key=lambda e: e.name.lower()):
            if e.name.startswith(".") or not e.is_file(follow_symlinks=False) or e.name.endswith((".part", ".crdownload", "~")): continue
            if time.time() - e.stat().st_mtime > 60: yield e.path
def plan(ai, progress=lambda t: None):
    """Liste (von, nach); verschiebt nichts"""
    out = []
    for path in list(loose()):
        name = os.path.basename(path); ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        folder = next((f for f, x in TYPES.items() if ext in x.split()), None)
        if ext in DOCS:
            progress(name)
            folder = "Dokumente/" + (ai(name, excerpt(path, ext)) if ai else "Sonstiges")
        if folder and os.path.dirname(path) != os.path.join(HOME, folder): out.append((path, os.path.join(HOME, folder, name)))
    return out
def free(path):
    a, b = os.path.splitext(path); i = 2
    while os.path.lexists(path): path = "%s (%d)%s" % (a, i, b); i += 1
    return path
def history():
    try:
        with open(LOG) as f: return json.load(f)
    except (OSError, ValueError): return []
def write(h):
    os.makedirs(CONF, exist_ok=True)
    with open(LOG + ".tmp", "w") as f: json.dump(h, f)
    os.replace(LOG + ".tmp", LOG)
def apply(moves):
    h = history(); run = {"moves": [], "dirs": []}; h.append(run); failed = 0
    for src, dst in moves:
        try:
            d = os.path.dirname(dst); new = []
            while not os.path.exists(d): new.append(d); d = os.path.dirname(d)
            os.makedirs(os.path.dirname(dst), exist_ok=True); run["dirs"] += new; dst = free(dst)
            run["moves"].append([src, dst]); write(h)   # erst merken, dann verschieben
            shutil.move(src, dst)
        except OSError:
            failed += 1
            if run["moves"] and run["moves"][-1] == [src, dst]: run["moves"].pop()
    if not run["moves"]: h.pop()
    write(h); return len(run["moves"]), failed
def undo():
    h = history()
    if not h: return 0, 0
    run = h.pop(); back = 0; left = []
    for src, dst in reversed(run["moves"]):
        try:
            if not os.path.lexists(dst) or os.path.lexists(src): raise OSError   # nie ueberschreiben
            os.makedirs(os.path.dirname(src), exist_ok=True); shutil.move(dst, src); back += 1
        except OSError: left.append([src, dst])
    for d in sorted(run["dirs"], key=len, reverse=True):
        try: os.rmdir(d)   # nur wenn leer
        except OSError: pass
    if left: h.append({"moves": left[::-1], "dirs": run["dirs"]})
    write(h); return back, len(left)
def installed(): return os.path.isfile(SERVER) and os.path.isfile(MODEL)
def download(progress):
    os.makedirs(KI, exist_ok=True)
    for url, target, digest in FILES:
        h = hashlib.sha256(); done = 0
        with urllib.request.urlopen(url, timeout=60) as r, open(target + ".part", "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b); h.update(b); done += len(b); progress("Lade KI … %d MB" % (done >> 20))
        if (total and done != total) or (digest and h.hexdigest() != digest): raise OSError("Download unvollständig oder beschädigt")
        os.replace(target + ".part", target)
        if target.endswith(".tar.gz"):
            with tarfile.open(target) as t: t.extractall(KI, filter="data")
            os.remove(target)
def with_ai(progress):
    progress("Starte KI …")
    p = subprocess.Popen([SERVER, "-m", MODEL, "--host", "127.0.0.1", "--port", str(PORT), "-c", "2048"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if p.poll() is not None: raise OSError("Die KI ist nicht gestartet")
            try: urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=2); break
            except OSError: time.sleep(1)
        else: raise OSError("Die KI braucht zu lange")
        return plan(ask, lambda n: progress("Lese " + n))
    finally: p.terminate()
def main():
    win = window(tr("Aufräumen"), 700, 520); box = Gtk.Box(orientation=1, spacing=10, margin=16); win.add(box)
    status = Gtk.Label(xalign=0, wrap=True); box.add(status)
    store = Gtk.ListStore(bool, str, str, str); view = Gtk.TreeView(model=store)
    tick = Gtk.CellRendererToggle(); tick.connect("toggled", lambda _, p: store[p].__setitem__(0, not store[p][0]))
    view.append_column(Gtk.TreeViewColumn("", tick, active=0))
    for i, t in ((1, tr("Datei")), (2, tr("Neuer Ordner"))):
        c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(ellipsize=3), text=i); c.set_expand(True); view.append_column(c)
    sc = Gtk.ScrolledWindow(); sc.add(view); box.pack_start(sc, True, True, 0)
    bar = Gtk.Box(spacing=8); box.add(bar); moves = []
    def say(t): GLib.idle_add(status.set_text, t)
    def background(work, done):
        bar.set_sensitive(False)
        def f():
            try: r, err = work(), None
            except Exception as e: r, err = None, e
            def end():
                bar.set_sensitive(True)
                if err: status.set_text("Hat nicht geklappt: %s" % err)
                else: done(r)
            GLib.idle_add(end)
        threading.Thread(target=f, daemon=True).start()
    def refresh():
        undo_b.set_sensitive(bool(history())); go_b.set_sensitive(len(store) > 0); ki_b.set_visible(not installed())
    def scan():
        store.clear()
        def show(found):
            moves[:] = found
            for src, dst in found: store.append([True, os.path.relpath(src, HOME), os.path.relpath(os.path.dirname(dst), HOME), src])
            status.set_text(tr("%d Dateien zum Sortieren. Noch wurde nichts verschoben.") % len(found) if found else tr("Alles aufgeräumt.")); refresh()
        background(lambda: with_ai(say) if installed() else plan(None), show)
    def go():
        chosen = [m for m, row in zip(moves, store) if row[0]]
        n, bad = apply(chosen); store.clear(); refresh()
        status.set_text(tr("%d Dateien verschoben.") % n + (" %d nicht möglich." % bad if bad else ""))
    def back():
        n, bad = undo(); store.clear(); refresh()
        status.set_text(tr("%d Dateien zurückgelegt.") % n + (" %d wurden inzwischen geändert oder verschoben." % bad if bad else ""))
    def get():
        if confirm(win, "Die KI einmalig herunterladen (ca. 420 MB)?"): background(lambda: download(say), lambda _: (status.set_text("KI ist bereit."), scan()))
    look_b = button(tr("Vorschau"), "view-refresh", scan, 18); go_b = button(tr("Sortieren"), "object-select", go, 18); go_b.get_style_context().add_class("suggested-action")
    undo_b = button(tr("Rückgängig"), "edit-undo", back, 18); ki_b = button(tr("KI laden"), "folder-download", get, 18)
    for b in (look_b, ki_b): bar.pack_start(b, False, False, 0)
    for b in (go_b, undo_b): bar.pack_end(b, False, False, 0)
    status.set_text("„Vorschau“ zeigt, was wohin käme." + ("" if installed() else " Ohne KI wird nur nach Dateityp sortiert."))
    win.show_all(); refresh(); Gtk.main()
if __name__ == "__main__": main()
