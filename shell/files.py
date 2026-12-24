#!/usr/bin/env python3
"""Bonbon Dateimanager"""
import os, sys, shutil, subprocess
from common import *
HOME = os.path.expanduser("~")
win = window("Dateien", 760, 470)
cwd = HOME; clip = None
store = Gtk.ListStore(str, GdkPixbuf.Pixbuf, str)
view = Gtk.IconView(model=store, pixbuf_column=1, text_column=0, item_width=96, activate_on_single_click=False)
path = Gtk.Label(xalign=0, ellipsize=1)
th = Gtk.IconTheme.get_default()
def pix(p):
    if os.path.isdir(p): names = ["folder"]
    else: names = Gio.content_type_get_icon(Gio.content_type_guess(p, None)[0]).get_names()
    i = th.choose_icon(names + ["text-x-generic"], 48, Gtk.IconLookupFlags.FORCE_SIZE)
    return i.load_icon()
def go(d):
    global cwd
    try: items = os.listdir(d)
    except OSError as e: return message(win, str(e))
    cwd = d; store.clear(); path.set_text(d.replace(HOME, "Persönlicher Ordner", 1))
    for n in sorted(items, key=lambda n: (not os.path.isdir(os.path.join(d, n)), n.lower())):
        if not n.startswith("."):
            p = os.path.join(d, n); store.append([n, pix(p), p])
def selected(): return [store[i][2] for i in view.get_selected_items()]
def openf(_, i):
    p = store[i][2]
    if os.path.isdir(p): go(p)
    else: subprocess.Popen(["xdg-open", p])
view.connect("item-activated", openf)
def ask(title, text=""):
    d = Gtk.Dialog(title=title, transient_for=win); d.add_buttons("Abbrechen", 0, "OK", 1); d.set_default_response(1)
    e = Gtk.Entry(text=text, activates_default=True, margin=12); d.get_content_area().add(e); d.show_all()
    r = d.run(); t = e.get_text().strip(); d.destroy()
    return t if r == 1 and t and "/" not in t and t not in (".", "..") else None
def safe(f):
    try: f()
    except Exception as e: message(win, str(e))
    go(cwd)
def newdir():
    n = ask("Neuer Ordner")
    if n: safe(lambda: os.mkdir(os.path.join(cwd, n)))
def rename():
    s = selected()
    if len(s) != 1: return
    n = ask("Umbenennen", os.path.basename(s[0]))
    if not n: return
    t = os.path.join(cwd, n)
    if os.path.exists(t): return message(win, "Den Namen gibt es schon.")
    safe(lambda: os.rename(s[0], t))
def remember(cut):
    global clip
    clip = (selected(), cut)
def paste():
    global clip
    if not clip: return
    def do():
        for s in clip[0]:
            t = os.path.join(cwd, os.path.basename(s))
            if clip[1] and s == t: continue
            while os.path.exists(t):
                a, b = os.path.splitext(t); t = a + " (Kopie)" + b
            if clip[1]: shutil.move(s, t)
            elif os.path.isdir(s): shutil.copytree(s, t, symlinks=True)
            else: shutil.copy2(s, t)
    safe(do)
    if clip[1]: clip = None
def trash():
    s = selected()
    if s: safe(lambda: [Gio.File.new_for_path(p).trash(None) for p in s])
view.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
root = Gtk.Box(orientation=1); bar = Gtk.Box(spacing=4); bar.get_style_context().add_class("toolbar")
bar.add(button("", "go-up", lambda: go(os.path.dirname(cwd)), 20)); bar.pack_start(path, True, True, 8)
for tip, ic, cb in [("Neuer Ordner","folder-new",newdir), ("Kopieren","edit-copy",lambda: remember(False)),
        ("Ausschneiden","edit-cut",lambda: remember(True)), ("Einfügen","edit-paste",paste),
        ("Umbenennen","document-edit",rename), ("In den Papierkorb","user-trash",trash)]:
    b = button("", ic, cb, 20); b.set_tooltip_text(tip); bar.add(b)
root.add(bar); body = Gtk.Box()
side = Gtk.Box(orientation=1, margin=6)
for n, ic, sub in [("Persönlich","user-home",""), ("Dokumente","folder-documents","Dokumente"), ("Downloads","folder-download","Downloads"), ("Musik","folder-music","Musik"), ("Videos","folder-videos","Videos"), ("Bilder","folder-pictures","Bilder")]:
    p = os.path.join(HOME, sub).rstrip("/"); os.makedirs(p, exist_ok=True)
    b = button(n, ic, lambda p=p: go(p), 22); b.set_relief(Gtk.ReliefStyle.NONE); side.add(b)
body.add(side); sc = Gtk.ScrolledWindow(); sc.add(view); body.pack_start(sc, True, True, 0)
root.pack_start(body, True, True, 0); win.add(root); go(sys.argv[1] if len(sys.argv) > 1 else HOME); win.show_all(); Gtk.main()
