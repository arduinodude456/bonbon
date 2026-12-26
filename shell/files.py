#!/usr/bin/env python3
"""Bonbon Dateimanager"""
import os, sys, shutil, subprocess, threading, time
from common import *
from i18n import tr
HOME = os.path.expanduser("~")
TRASH = os.path.join(HOME, ".local/share/Trash/files")
win = window(tr("Dateien"), 860, 540)
cwd = HOME; clip = None; back = []; fwd = []; hidden = False; listmode = False; watch = None; pending = []
# Name, Icon, Pfad, Info, Ordner
store = Gtk.ListStore(str, GdkPixbuf.Pixbuf, str, str, bool)
th = Gtk.IconTheme.get_default()
def size_text(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1000: return "%.0f %s" % (n, u) if u in ("B", "KB") else "%.1f %s" % (n, u)
        n /= 1000
    return "%.1f TB" % n
def pix(p, isdir):
    size = 24 if listmode else 48
    if isdir: names = ["folder"]
    else:
        kind = Gio.content_type_guess(p, None)[0]
        try:
            if kind.startswith("image/") and os.path.getsize(p) < 8_000_000:
                return GdkPixbuf.Pixbuf.new_from_file_at_size(p, size + 16, size)
        except (GLib.Error, OSError): pass
        names = Gio.content_type_get_icon(kind).get_names()
    return th.choose_icon(names + ["text-x-generic"], size, Gtk.IconLookupFlags.FORCE_SIZE).load_icon()
def fill():
    q = search.get_text().lower(); store.clear()
    try: items = list(os.scandir(cwd))
    except OSError as e: return message(win, str(e))
    for e in sorted(items, key=lambda e: (not e.is_dir(), e.name.lower())):
        if (e.name.startswith(".") and not hidden) or q not in e.name.lower(): continue
        try:
            st = e.stat(); d = e.is_dir()
            info = (tr("Ordner") if d else size_text(st.st_size)) + "   " + time.strftime("%d.%m.%Y", time.localtime(st.st_mtime))
        except OSError: d, info = False, "?"
        store.append([e.name, pix(e.path, d), e.path, info, d])
    status()
def status(*_):
    s = selected()
    text = tr("%d ausgewählt") % len(s) if s else tr("%d Elemente") % len(store)
    try: text += tr("   ·   %s frei") % size_text(shutil.disk_usage(cwd).free)
    except OSError: pass
    stat.set_text(text)
def later(*_):
    if not pending:
        def go_(): pending.clear(); fill(); return False
        pending.append(GLib.timeout_add(600, go_))
def go(d, history=True):
    global cwd, watch
    if not os.path.isdir(d): return message(win, tr("Ordner nicht gefunden."))
    if history and d != cwd: back.append(cwd); fwd.clear()
    cwd = d; path.set_text(d); search.set_text(""); fill()
    if watch: watch.cancel()
    watch = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.NONE, None); watch.connect("changed", later)
    empty_b.set_visible(d == TRASH)
def goback():
    if back: fwd.append(cwd); go(back.pop(), False)
def goforward():
    if fwd: back.append(cwd); go(fwd.pop(), False)
def selected():
    if listmode:
        m, rows = tree.get_selection().get_selected_rows(); return [m[r][2] for r in rows]
    return [store[i][2] for i in icons.get_selected_items()]
def openp(p):
    if os.path.isdir(p): go(p)
    else: subprocess.Popen(["xdg-open", p])
def ask(title, text=""):
    d = Gtk.Dialog(title=title, transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
    e = Gtk.Entry(text=text, activates_default=True, margin=12); d.get_content_area().add(e); d.show_all()
    r = d.run(); t = e.get_text().strip(); d.destroy()
    return t if r == 1 and t and "/" not in t and t not in (".", "..") else None
def work(text, f):
    """Lange Dateiaktionen im Hintergrund"""
    spin.show(); spin.start(); stat.set_text(text)
    def run():
        err = None
        try: f()
        except Exception as e: err = str(e)
        def done():
            spin.stop(); spin.hide(); fill()
            if err: message(win, err)
        GLib.idle_add(lambda: done() and False)
    threading.Thread(target=run, daemon=True).start()
def free_name(t):
    a, b = os.path.splitext(t); i = 1
    while os.path.lexists(t): t = "%s (Kopie%s)%s" % (a, "" if i == 1 else " %d" % i, b); i += 1
    return t
def newdir():
    n = ask(tr("Neuer Ordner"))
    if n: work("Erstelle …", lambda: os.mkdir(os.path.join(cwd, n)))
def newfile():
    n = ask(tr("Neue Textdatei"), "Neu.txt")
    if n: work("Erstelle …", lambda: open(os.path.join(cwd, n), "x").close())
def rename():
    s = selected()
    if len(s) != 1: return
    n = ask(tr("Umbenennen"), os.path.basename(s[0]))
    if not n or n == os.path.basename(s[0]): return
    t = os.path.join(os.path.dirname(s[0]), n)
    if os.path.lexists(t): return message(win, tr("Den Namen gibt es schon."))
    work("Benenne um …", lambda: os.rename(s[0], t))
def remember(cut):
    global clip
    if selected(): clip = (selected(), cut); stat.set_text("%d zum %s gemerkt" % (len(clip[0]), "Verschieben" if cut else tr("Kopieren")))
def paste():
    global clip
    if not clip: return
    files, cut = clip; dest = cwd
    if cut: clip = None
    def do():
        for s in files:
            t = os.path.join(dest, os.path.basename(s))
            if cut and s == t: continue
            if os.path.isdir(s) and (dest + "/").startswith(s + "/"): raise OSError("Ein Ordner passt nicht in sich selbst.")
            t = free_name(t)
            if cut: shutil.move(s, t)
            elif os.path.isdir(s): shutil.copytree(s, t, symlinks=True)
            else: shutil.copy2(s, t)
    work("Verschiebe …" if cut else "Kopiere …", do)
def delete():
    s = selected()
    if s and confirm(win, tr("%d Element(e) endgültig löschen?") % len(s)):
        work("Lösche …", lambda: [shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p) for p in s])
def trash():
    s = selected()
    if not s: return
    if cwd.startswith(TRASH): return delete()
    def do():
        for p in s: Gio.File.new_for_path(p).trash(None)
    def guarded():
        try: do()
        except GLib.Error: raise OSError("Hier gibt es keinen Papierkorb. Mit Umschalt+Entf endgültig löschen.")
    work("In den Papierkorb …", guarded)
def empty():
    if confirm(win, tr("Papierkorb endgültig leeren?")): work("Leere …", lambda: subprocess.run(["gio", "trash", "--empty"], check=True))
def compress():
    s = selected()
    if not s: return
    n = ask(tr("Als ZIP packen"), os.path.basename(s[0]) + ".zip")
    if not n: return
    out = free_name(os.path.join(cwd, n))
    def do():
        import zipfile
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in s:
                base = os.path.dirname(p)
                if os.path.isdir(p):
                    for d, _, fs in os.walk(p):
                        z.write(d, os.path.relpath(d, base))
                        for f in fs: z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), base))
                else: z.write(p, os.path.basename(p))
    work("Packe …", do)
def extract(p):
    out = free_name(os.path.splitext(p)[0].removesuffix(".tar"))
    def do():
        os.mkdir(out)
        if p.lower().endswith(".zip"): shutil.unpack_archive(p, out)
        else:
            import tarfile
            with tarfile.open(p) as t: t.extractall(out, filter="data")
    work("Entpacke …", do)
def openwith(p):
    d = Gtk.AppChooserDialog(gfile=Gio.File.new_for_path(p), transient_for=win)
    if d.run() == Gtk.ResponseType.OK:
        a = d.get_app_info()
        if a: a.launch([Gio.File.new_for_path(p)], None)
    d.destroy()
def props():
    s = selected() or [cwd]
    def total(p):
        if not os.path.isdir(p) or os.path.islink(p): return os.lstat(p).st_size
        n = 0
        for d, _, fs in os.walk(p):
            for f in fs:
                try: n += os.lstat(os.path.join(d, f)).st_size
                except OSError: pass
        return n
    try: message(win, "%s\n\nGröße: %s\nOrt: %s" % (os.path.basename(s[0]) if len(s) == 1 else tr("%d Elemente") % len(s), size_text(sum(map(total, s))), os.path.dirname(s[0])))
    except OSError as e: message(win, str(e))
def menu(e):
    s = selected(); m = Gtk.Menu(); items = []
    if len(s) == 1:
        p = s[0]; items += [(tr("Öffnen"), lambda: openp(p))]
        if not os.path.isdir(p): items.append((tr("Öffnen mit …"), lambda: openwith(p)))
        if p.lower().endswith((".html", ".htm")): items.append(("Mit Webify bearbeiten", lambda: subprocess.Popen([sys.executable, os.path.join(BASE, "shell", "webify.py"), p])))
        if p.lower().endswith((".zip", ".tar", ".tar.gz", ".tgz", ".tar.xz")): items.append((tr("Hier entpacken"), lambda: extract(p)))
    if s:
        items += [(tr("Kopieren"), lambda: remember(False)), (tr("Ausschneiden"), lambda: remember(True))]
        if len(s) == 1: items.append((tr("Umbenennen"), rename))
        items += [(tr("Als ZIP packen"), compress), (tr("In den Papierkorb"), trash), (tr("Endgültig löschen"), delete)]
    else: items += [(tr("Neuer Ordner"), newdir), (tr("Neue Textdatei"), newfile)]
    if clip: items.append((tr("Einfügen"), paste))
    items.append((tr("Eigenschaften"), props))
    for t, cb in items:
        i = Gtk.MenuItem(label=t); i.connect("activate", lambda _, cb=cb: cb()); m.add(i)
    m.show_all(); m.popup_at_pointer(e)
def click(w, e):
    if e.button != 3: return False
    if listmode:
        r = w.get_path_at_pos(int(e.x), int(e.y)); sel = w.get_selection()
        if not r: sel.unselect_all()
        elif not sel.path_is_selected(r[0]): sel.unselect_all(); sel.select_path(r[0])
    else:
        r = w.get_path_at_pos(e.x, e.y)
        if not r: w.unselect_all()
        elif not w.path_is_selected(r): w.unselect_all(); w.select_path(r)
    menu(e); return True
icons = Gtk.IconView(model=store, pixbuf_column=1, text_column=0, item_width=96)
icons.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
icons.connect("item-activated", lambda _, i: openp(store[i][2])); icons.connect("selection-changed", status)
tree = Gtk.TreeView(model=store, rubber_banding=True)
col = Gtk.TreeViewColumn(tr("Name")); r = Gtk.CellRendererPixbuf(); col.pack_start(r, False); col.add_attribute(r, "pixbuf", 1)
r = Gtk.CellRendererText(ellipsize=3); col.pack_start(r, True); col.add_attribute(r, "text", 0); col.set_expand(True); tree.append_column(col)
tree.append_column(Gtk.TreeViewColumn(tr("Größe / Datum"), Gtk.CellRendererText(), text=3))
tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE); tree.get_selection().connect("changed", status)
tree.connect("row-activated", lambda _, p, c: openp(store[p][2]))
for w in (icons, tree): w.connect("button-press-event", click)
def toggle_view():
    global listmode
    listmode = not listmode; fill(); views.set_visible_child_name("list" if listmode else "icons")
def toggle_hidden():
    global hidden
    hidden = not hidden; fill()
def key(_, e):
    ctrl = e.state & Gdk.ModifierType.CONTROL_MASK; k = Gdk.keyval_name(e.keyval)
    if path.has_focus() or search.has_focus():
        if k == "Escape": search.set_text(""); path.set_text(cwd); (listmode and tree or icons).grab_focus(); return True
        return False
    if ctrl:
        f = {"c": lambda: remember(False), "x": lambda: remember(True), "v": paste, "h": toggle_hidden, "l": path.grab_focus, "f": search.grab_focus,
             "a": lambda: tree.get_selection().select_all() if listmode else icons.select_all()}.get(k)
    else:
        f = {"Delete": delete if e.state & Gdk.ModifierType.SHIFT_MASK else trash, "F2": rename, "F5": fill,
             "BackSpace": lambda: go(os.path.dirname(cwd))}.get(k)
    if f: f(); return True
    return False
win.connect("key-press-event", key)
root = Gtk.Box(orientation=1); bar = Gtk.Box(spacing=4); bar.get_style_context().add_class("toolbar")
def tool(tip, ic, cb):
    b = button("", ic, cb, 20); b.set_tooltip_text(tip); bar.add(b); return b
tool(tr("Zurück"), "go-previous", goback); tool(tr("Vor"), "go-next", goforward); tool(tr("Hoch"), "go-up", lambda: go(os.path.dirname(cwd)))
path = Gtk.Entry(); path.connect("activate", lambda e: go(os.path.expanduser(e.get_text()))); bar.pack_start(path, True, True, 4)
search = Gtk.SearchEntry(placeholder_text=tr("Filtern …"), width_chars=14); search.connect("search-changed", lambda *_: fill()); bar.add(search)
tool(tr("Neuer Ordner"), "folder-new", newdir); tool(tr("Einfügen"), "edit-paste", paste); tool(tr("Symbole / Liste"), "view-list", toggle_view); tool(tr("Versteckte Dateien"), "view-reveal-symbolic", toggle_hidden)
root.add(bar); body = Gtk.Box()
side = Gtk.Box(orientation=1, margin=6, spacing=2); side.get_style_context().add_class("places")
def place(box, n, ic, cb):
    b = button(n, ic, cb, 22); b.set_relief(Gtk.ReliefStyle.NONE); box.pack_start(b, True, True, 0); return b
for n, ic, sub in [(tr("Persönlich"),"user-home",""), (tr("Schreibtisch"),"user-desktop","Desktop"), ("Dokumente","folder-documents","Dokumente"), ("Downloads","folder-download","Downloads"), ("Musik","folder-music","Musik"), ("Videos","folder-videos","Videos"), ("Bilder","folder-pictures","Bilder")]:
    p = os.path.join(HOME, sub).rstrip("/"); os.makedirs(p, exist_ok=True)
    r = Gtk.Box(); place(r, n, ic, lambda p=p: go(p)); side.add(r)
os.makedirs(TRASH, exist_ok=True)
r = Gtk.Box(); place(r, tr("Papierkorb"), "user-trash", lambda: go(TRASH)); side.add(r)
side.add(Gtk.Label(label=tr("Laufwerke"), xalign=0, margin_top=8))
drivebox = Gtk.Box(orientation=1, spacing=2); side.add(drivebox)
monitor = Gio.VolumeMonitor.get()
def open_volume(v):
    if v.get_mount(): return go(v.get_mount().get_root().get_path())
    def done(v, res):
        try: v.mount_finish(res)
        except GLib.Error as e: return message(win, e.message)
        if v.get_mount(): go(v.get_mount().get_root().get_path())
    v.mount(Gio.MountMountFlags.NONE, Gtk.MountOperation(parent=win), None, done)
def eject(v):
    m = v.get_mount() if v else None
    if m and m.get_root().get_path() and (cwd + "/").startswith(m.get_root().get_path() + "/"): go(HOME)
    def done(o, res, finish):
        try: finish(res); message(win, "Kann jetzt abgezogen werden.")
        except GLib.Error as e: message(win, "Noch in Benutzung: " + e.message)
    flags, op = Gio.MountUnmountFlags.NONE, Gtk.MountOperation(parent=win)
    if v.can_eject(): v.eject_with_operation(flags, op, None, lambda o, r: done(o, r, o.eject_with_operation_finish))
    elif m: m.unmount_with_operation(flags, op, None, lambda o, r: done(o, r, o.unmount_with_operation_finish))
def drives(*_):
    for c in drivebox.get_children(): c.destroy()
    r = Gtk.Box(); place(r, tr("System"), "drive-harddisk", lambda: go("/")); drivebox.add(r)
    for v in monitor.get_volumes():
        r = Gtk.Box(); place(r, v.get_name()[:18], "drive-removable-media", lambda v=v: open_volume(v))
        if v.get_mount() or v.can_eject():
            b = button("", "media-eject", lambda v=v: eject(v), 16); b.set_relief(Gtk.ReliefStyle.NONE); b.set_tooltip_text(tr("Auswerfen")); r.add(b)
        drivebox.add(r)
    for m in monitor.get_mounts():
        p = m.get_root().get_path()
        if not m.get_volume() and p: r = Gtk.Box(); place(r, m.get_name()[:18], "folder-remote", lambda p=p: go(p)); drivebox.add(r)
    drivebox.show_all()
for s in ("volume-added", "volume-removed", "volume-changed", "mount-added", "mount-removed"): monitor.connect(s, drives)
drives()
sidesc = Gtk.ScrolledWindow(); sidesc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sidesc.add(side); body.add(sidesc)
views = Gtk.Stack()
for n, w in (("icons", icons), ("list", tree)):
    sc = Gtk.ScrolledWindow(); sc.add(w); views.add_named(sc, n)
body.pack_start(views, True, True, 0); root.pack_start(body, True, True, 0)
foot = Gtk.Box(spacing=8, margin=4); spin = Gtk.Spinner(); spin.set_no_show_all(True); stat = Gtk.Label(xalign=0); foot.add(spin); foot.add(stat)
empty_b = button(tr("Papierkorb leeren"), "user-trash", empty, 16); empty_b.set_no_show_all(True); foot.pack_end(empty_b, False, False, 0)
for c in empty_b.get_children(): c.show_all()
root.add(foot); win.add(root)
start = sys.argv[1] if len(sys.argv) > 1 else HOME
win.show_all(); go(start if os.path.isdir(start) else HOME, False); icons.grab_focus(); Gtk.main()
