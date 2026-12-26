#!/usr/bin/env python3
"""Bonbon Task-Manager: Auslastung ansehen, haengende Programme beenden"""
import signal, shutil
from common import *

TICK = os.sysconf("SC_CLK_TCK"); PAGE = os.sysconf("SC_PAGE_SIZE")

def cpu_times():
    with open("/proc/stat") as f: v = [int(x) for x in f.readline().split()[1:9]]
    return sum(v), v[3] + v[4]          # gesamt, untaetig

def memory():
    with open("/proc/meminfo") as f: m = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in f}
    return m["MemTotal"] - m["MemAvailable"], m["MemTotal"]

def processes(only_own=True):
    """pid -> (Name, CPU-Ticks, RAM in Byte, Startzeit)"""
    out = {}
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            if only_own and os.stat("/proc/" + d).st_uid != os.getuid(): continue
            with open("/proc/%s/stat" % d) as f: s = f.read()
            with open("/proc/%s/cmdline" % d, "rb") as f: cmd = f.read().decode(errors="replace").split("\0")
        except OSError: continue          # Prozess ist gerade verschwunden
        name = s[s.index("(") + 1:s.rindex(")")]; v = s[s.rindex(")") + 2:].split()
        # Bei Python-Programmen den Skriptnamen zeigen
        if name.startswith("python"):
            name = next((os.path.basename(a) for a in cmd[1:] if a.endswith(".py")), name)
        out[int(d)] = (name, int(v[11]) + int(v[12]), int(v[21]) * PAGE, v[19])
    return out

def mb(b): return "%.1f GB" % (b / 2**30) if b >= 2**30 else "%d MB" % (b / 2**20)

win = window("Task-Manager", 620, 500)
root = Gtk.Box(orientation=1, spacing=8, margin=12)
bars = []
for title in ("Prozessor", "Arbeitsspeicher", "Speicherplatz"):
    row = Gtk.Box(spacing=10); l = Gtk.Label(label=title, xalign=0); l.set_size_request(130, -1); row.add(l)
    p = Gtk.ProgressBar(show_text=True, valign=Gtk.Align.CENTER); row.pack_start(p, True, True, 0); root.add(row); bars.append(p)
# Spalten: Name, CPU %, RAM Byte, PID, Startzeit
store = Gtk.ListStore(str, float, float, int, str)
view = Gtk.TreeView(model=store); view.set_search_column(0)
def column(title, col, fmt):
    r = Gtk.CellRendererText(); c = Gtk.TreeViewColumn(title, r)
    c.set_cell_data_func(r, lambda _, cell, m, it, __: cell.set_property("text", fmt(m[it][col])))
    c.set_sort_column_id(col); c.set_expand(col == 0); c.set_resizable(True); view.append_column(c)
column("Programm", 0, str); column("CPU", 1, lambda v: "%.0f %%" % v); column("RAM", 2, mb); column("PID", 3, str)
store.set_sort_column_id(2, Gtk.SortType.DESCENDING)
sc = Gtk.ScrolledWindow(); sc.add(view); root.pack_start(sc, True, True, 0)

last = {}; last_cpu = cpu_times(); own = True
def update():
    global last, last_cpu
    now = cpu_times(); total = max(1, now[0] - last_cpu[0])
    used = max(0.0, min(1.0, 1 - (now[1] - last_cpu[1]) / total)); seconds = total / TICK / (os.cpu_count() or 1)
    last_cpu = now
    ram, ram_all = memory(); disk = shutil.disk_usage("/")
    for bar, f, text in ((bars[0], used, "%.0f %%" % (used * 100)), (bars[1], ram / ram_all, "%s von %s" % (mb(ram), mb(ram_all))),
                         (bars[2], disk.used / disk.total, "%s frei" % mb(disk.free))):
        bar.set_fraction(f); bar.set_text(text)
    procs = processes(own)
    rows = {}
    for row in store: rows[row[3]] = row.iter
    # Zeilen nur aendern statt neu aufbauen: Auswahl und Scrollposition bleiben
    for pid, it in rows.items():
        if pid not in procs: store.remove(it)
    for pid, (name, ticks, mem, start) in procs.items():
        old = last.get(pid)
        cpu = 100 * (ticks - old[1]) / TICK / seconds / (os.cpu_count() or 1) if old and old[3] == start and seconds > 0 else 0.0
        values = [name, max(0.0, cpu), float(mem), pid, start]
        if pid in rows: store[rows[pid]] = values
        else: store.append(values)
    last = procs
    return True

def end(force=False):
    model, it = view.get_selection().get_selected()
    if not it: return message(win, "Bitte zuerst ein Programm anklicken.")
    name, pid, start = model[it][0], model[it][3], model[it][4]
    warn = "\nNicht gespeicherte Daten gehen verloren." 
    if name in ("bonbonwm", "panel.py", "Xorg"): warn = "\nDas gehoert zum Desktop, du wirst wahrscheinlich abgemeldet!"
    if not confirm(win, "%s %s?%s" % (name, "sofort abwürgen" if force else "beenden", warn)): return
    current = processes(False).get(pid)
    if not current or current[3] != start: return      # schon beendet, PID evtl. neu vergeben
    try: os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
    except ProcessLookupError: pass
    except PermissionError: message(win, "Dafür fehlen die Rechte.")

def show_all_users(box):
    global own
    own = not box.get_active(); update()

foot = Gtk.Box(spacing=8)
every = Gtk.CheckButton(label="Alle Prozesse"); every.connect("toggled", show_all_users); foot.add(every)
foot.pack_end(button("Beenden", "process-stop", end), False, False, 0)
foot.pack_end(button("Sofort abwürgen", "edit-delete", lambda: end(True)), False, False, 0)
root.add(foot)
win.add(root); update(); GLib.timeout_add_seconds(2, update); win.show_all(); Gtk.main()
