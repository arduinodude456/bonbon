#!/usr/bin/env python3
"""DChat: gleicher Server und gleiches Protokoll wie das AppDock-Plugin"""
import base64, datetime, json, re, secrets, threading, urllib.error, urllib.parse, urllib.request
from common import *

PUBLIC = "https://appdock-bd7bcrzm.manus.space"
PRIVATE = "https://qndwbriqomqqaqhkasbh.supabase.co/functions/v1/quick-endpoint"
KEY = "sb_publishable_UAIcZameyUZHtEB-NY1ffQ_TfF67BjS"  # oeffentlicher Schluessel aus dem Lua-Programm
STICKER, REPLY = "\u2064", "\u2063"
MAX_IMG = 512 * 1024
STORE = os.path.join(CONF, "dchat.json")

try:
    with open(STORE) as f: me = json.load(f)
except (OSError, ValueError): me = {}

def store():
    os.makedirs(CONF, exist_ok=True)
    with os.fdopen(os.open(STORE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(me, f)
    os.replace(STORE + ".tmp", STORE)

def http(method, path, body=None, auth=False, private=False):
    h = {"Accept": "application/json", "User-Agent": "Bonbon-DChat/1.0"}
    if private: h["apikey"] = KEY
    if body is not None: h["Content-Type"] = "application/json"
    if auth: h.update({"x-dchat-device-id": me["id"], "x-dchat-device-secret": me["secret"]})
    url = (PRIVATE if private else PUBLIC) + "/api/dchat/v1" + path
    req = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r: return json.loads(r.read(4 << 20))
    except urllib.error.HTTPError as e:
        try: text = json.loads(e.read())["error"]["message"]
        except Exception: text = "Der Dienst hat die Anfrage abgelehnt (%d)." % e.code
        err = RuntimeError(text); err.code = e.code; raise err

def run(job, done=lambda r: None, fail=None):
    """Netzwerk im Hintergrund, Ergebnis zurueck in die Oberflaeche"""
    def work():
        try: r = job()
        except Exception as e: GLib.idle_add(fail or say, str(e)); return
        GLib.idle_add(done, r)
    threading.Thread(target=work, daemon=True).start()

def register(private):
    return http("POST", "/devices", {"deviceId": me["id"], "deviceSecret": me["secret"], "displayName": me["name"]}, private=private)

def private_call(method, path, body=None):
    try: return http(method, path, body, True, True)
    except RuntimeError as e:
        if getattr(e, "code", 0) != 401: raise
        register(True); return http(method, path, body, True, True)

def ask(title, value="", buttons=("OK",)):
    d = Gtk.Dialog(title=title, transient_for=win, modal=True)
    d.add_button("Abbrechen", 0)
    for n, b in enumerate(buttons, 1): d.add_button(b, n)
    e = Gtk.Entry(text=value, margin=12, width_chars=36, activates_default=True)
    d.get_content_area().add(e); d.set_default_response(len(buttons)); d.show_all()
    r = d.run(); text = e.get_text().strip(); d.destroy()
    return (buttons[r - 1], text) if r > 0 else (None, "")

def say(text): status.set_text(text)

# ---- Identitaet ----
def import_account(*_):
    """Konto vom Reader aus KOReaders settings.reader.lua uebernehmen"""
    global shown
    if me.get("id") and not confirm(win, "Das Konto %s auf diesem Gerät durch das Reader-Konto ersetzen?" % me["name"]): return
    d = Gtk.FileChooserDialog(title="settings.reader.lua vom Reader auswählen", transient_for=win)
    d.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Übernehmen", Gtk.ResponseType.OK)
    path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None; d.destroy()
    if not path: return
    try:
        with open(path, encoding="utf-8", errors="replace") as f: text = f.read()
    except OSError as e: return say("Datei nicht lesbar: %s" % e)
    found = {}
    for key, field in (("id", "device_id"), ("secret", "device_secret"), ("name", "display_name")):
        m = re.search(r'\["%s"\]\s*=\s*"((?:[^"\\]|\\.)+)"' % field, text)
        if not m: return say("In dieser Datei ist kein DChat-Konto.")
        found[key] = re.sub(r"\\(.)", r"\1", m[1])
    me.clear(); me.update(found); store(); account.set_label("Konto löschen / abmelden")
    shown = None; say("Angemeldet als " + me["name"]); refresh_people(); sync()

def identity(*_):
    if me.get("id"):
        d = Gtk.MessageDialog(transient_for=win, text="DChat-Konto von %s auf beiden Diensten löschen? Öffentliche Nachrichten bleiben sichtbar." % me["name"])
        d.add_button("Abbrechen", 0); d.add_button("Nur hier abmelden", 2); d.add_button("Konto löschen", 1)
        choice = d.run(); d.destroy()
        if choice == 2:
            me.clear(); store(); people.select_row(people.get_row_at_index(0)); refresh_people()
            account.set_label("Konto erstellen"); return say("Abgemeldet.")
        if choice != 1: return
        def delete():
            errors = []
            for p in (False, True):
                try: http("DELETE", "/devices", auth=True, private=p)
                except Exception as e: errors.append(str(e))
            if len(errors) == 2: raise RuntimeError(errors[0])
        def gone(_):
            me.clear(); store(); refresh_people(); account.set_label("Konto erstellen"); say("Konto gelöscht.")
        return run(delete, gone)
    ok, name = ask("Anzeigename (3–24 Zeichen)")
    if not ok: return
    if not 3 <= len(name) <= 24: return say("Der Name braucht 3 bis 24 Zeichen.")
    me.update(id="dch_" + secrets.token_hex(12), secret=secrets.token_hex(24), name=name)
    def create():
        register(False)
        try: register(True)
        except Exception: pass   # wird beim ersten privaten Zugriff nachgeholt
    def done(_):
        store(); account.set_label("Konto löschen / abmelden"); say("Angemeldet als " + name); refresh_people()
    def failed(text): me.clear(); say(text)
    run(create, done, failed)

# ---- Kontakte ----
def person(pid, title):
    r = Gtk.ListBoxRow(); r.pid = pid; r.title = title
    r.add(Gtk.Label(label=title, xalign=0, margin=10, ellipsize=3)); return r

def refresh_people(query=""):
    def show(found):
        hidden = me.get("hidden", [])
        for r in people.get_children()[1:]: people.remove(r)
        for x in found:
            if x["deviceId"] != me.get("id") and x["deviceId"] not in hidden:
                n = x.get("unreadCount") or 0
                people.add(person(x["deviceId"], x["displayName"] + (" (%d)" % int(n) if int(n) else "")))
        people.show_all()
    if not me.get("id"): return show([])
    q = "?limit=30" + ("&q=" + urllib.parse.quote(query) if query else "")
    run(lambda: private_call("GET", "/recipients" + q)["recipients"], show)

def open_chat(_, row):
    global chat, shown
    if row is None or row.pid == chat: return
    chat, shown = row.pid, None
    heading.set_text(row.title); attach.set_visible(bool(chat)); remove.set_visible(bool(chat)); wipe.set_visible(bool(chat))
    for c in messages.get_children(): c.destroy()
    sync()

def hide_contact(*_):
    me.setdefault("hidden", []).append(chat); store(); people.select_row(people.get_row_at_index(0)); refresh_people()

def delete_chat(*_):
    if confirm(win, "Chat und alle Nachrichten für beide Seiten vom Server löschen?"):
        rid = chat
        run(lambda: private_call("DELETE", "/dms/" + rid), lambda _: (people.select_row(people.get_row_at_index(0)), say("Chat gelöscht.")))

# ---- Nachrichten ----
def sync(*_):
    rid = chat
    if rid in busy or (rid and not me.get("id")): return True
    busy.add(rid)
    def job():
        if rid: return private_call("GET", "/dms/%s?limit=60" % rid)["conversation"]["messages"]
        return http("GET", "/messages?limit=60")["messages"]
    def done(found):
        busy.discard(rid)
        if rid == chat: show(found)
    def failed(text): busy.discard(rid); say(text)
    run(job, done, failed)
    return True

def when(value):
    try: return datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except (ValueError, AttributeError): return None

def picture(data):
    loader = GdkPixbuf.PixbufLoader()
    try: loader.write(base64.b64decode(data)); loader.close()
    except Exception: return None
    anim = loader.get_animation()
    if anim is None: return None
    if not anim.is_static_image() and anim.get_width() <= 512: return Gtk.Image.new_from_animation(anim)
    p = loader.get_pixbuf(); f = min(1, 320 / p.get_width(), 320 / p.get_height())
    return Gtk.Image.new_from_pixbuf(p.scale_simple(max(1, int(p.get_width() * f)), max(1, int(p.get_height() * f)), GdkPixbuf.InterpType.BILINEAR))

def show(found):
    global shown
    sig = [(str(m.get("id")), m.get("readAt")) for m in found]
    if sig == shown: return
    if shown is not None and not win.is_active():
        old = {i for i, _ in shown}
        for m in found:
            fremd = m.get("senderDeviceId") != me.get("id") if chat else m.get("authorName") != me.get("name")
            if str(m.get("id")) not in old and fremd:
                notify("DChat: %s" % m.get("authorName", "?"), (m.get("body") or "Bild").replace(STICKER, "")[:120], "internet-chat")
    shown = sig
    for c in messages.get_children(): c.destroy()
    limit = datetime.datetime.now().astimezone() - datetime.timedelta(days=3)   # wie im Lua-Programm
    for m in sorted(found, key=lambda m: int(m["id"])):
        t = when(m.get("createdAt"))
        if t and t < limit: continue
        own = m.get("senderDeviceId") == me.get("id") if chat else m.get("authorName") == me.get("name")
        body = (m.get("body") or "").replace(STICKER, "").strip(); quote = None
        if REPLY in body: quote, body = [s.strip() for s in body.split(REPLY, 1)]
        card = Gtk.Box(orientation=1, spacing=3, halign=2 if own else 1); card.get_style_context().add_class("card")
        def line(markup):
            l = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, max_width_chars=50, selectable=True); l.set_markup(markup); card.add(l)
        e = GLib.markup_escape_text
        line("<b>%s</b>" % e(m.get("authorName", "?")))
        if quote: line("<i>%s</i>" % e(quote))
        if m.get("attachmentData"):
            image = picture(m["attachmentData"])
            if image: card.add(image)
        if body: line(e(body))
        foot = Gtk.Box(spacing=8, halign=2)
        foot.add(Gtk.Label(label=(t.strftime("%d.%m. %H:%M") if t else "") + (("  ✓✓" if m.get("readAt") else "  ✓") if own and chat else "")))
        for text, cb in [("Antworten", answer)] + ([("Melden", report)] if not chat and not own else []):
            b = Gtk.Button(label=text, relief=2); b.connect("clicked", lambda _, cb=cb, m=m: cb(m)); foot.add(b)
        card.add(foot); messages.add(card)
    messages.show_all()
    def bottom():
        a = scroll.get_vadjustment(); a.set_value(a.get_upper())
    GLib.timeout_add(80, bottom)

def answer(m):
    global quoted
    text = (m.get("body") or "").replace(STICKER, "").split(REPLY)[-1].strip() or "Bild"
    quoted = "↪ %s: %s" % (m.get("authorName"), text[:140]); say(quoted); entry.grab_focus()

def report(m):
    kind, note = ask("Nachricht melden (Notiz optional)", buttons=("Spam", "Missbrauch"))
    if not kind: return
    if not me.get("id"): return say("Zum Melden erst ein Konto erstellen.")
    body = {"messageId": str(m["id"]), "category": "spam" if kind == "Spam" else "abuse"}
    if note: body["note"] = note[:280]
    run(lambda: http("POST", "/reports", body, True), lambda _: say("Meldung gesendet."))

def send(attachment=None):
    global quoted
    text = re.sub(r"\s+", " ", entry.get_text()).strip()
    if not text and not attachment: return
    if not me.get("id"): return say("Erst ein Konto erstellen.")
    if quoted: text = "%s %s %s" % (quoted, REPLY, text)
    rid, limit = chat, 1500 if chat else 500
    if len(text.encode()) > limit: return say("Zu lang (höchstens %d Zeichen)." % limit)
    box.set_sensitive(False); say("Wird gesendet …")
    def job():
        if rid: return private_call("POST", "/dms", {"recipientDeviceId": rid, "text": text, **({"attachment": attachment} if attachment else {})})
        return http("POST", "/messages", {"text": text}, True)
    def done(_):
        global quoted, shown
        quoted, shown = "", None; box.set_sensitive(True); entry.set_text(""); say("Gesendet ✓"); sync()
    def failed(t): box.set_sensitive(True); say("Senden fehlgeschlagen: " + t)
    run(job, done, failed)

def pick(*_):
    d = Gtk.FileChooserDialog(title="Bild senden", transient_for=win)
    d.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Senden", Gtk.ResponseType.OK)
    f = Gtk.FileFilter(); f.set_name("Bilder"); f.add_pixbuf_formats(); d.add_filter(f)
    path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None; d.destroy()
    if not path: return
    try:
        info, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
        mime = info.get_mime_types()[0]
        with open(path, "rb") as fh: data = fh.read(MAX_IMG + 1)
        if len(data) > MAX_IMG or mime not in ("image/png", "image/jpeg", "image/gif", "image/webp"):
            for side in (1600, 1200, 900, 600, 400):   # verkleinern (Animationen gehen dabei verloren)
                p = GdkPixbuf.Pixbuf.new_from_file_at_size(path, min(side, w), min(side, h)).apply_embedded_orientation()
                data = p.save_to_bufferv("jpeg", ["quality"], ["75"])[1]; mime = "image/jpeg"
                if len(data) <= MAX_IMG: break
        if len(data) > MAX_IMG: return say("Das Bild ist zu groß.")
    except Exception as e: return say("Bild nicht lesbar: %s" % e)
    send({"mime": mime, "data": base64.b64encode(data).decode()})

chat, shown, quoted, busy = None, None, "", set()
win = window("DChat", 860, 600)
root = Gtk.Box(); left = Gtk.Box(orientation=1, spacing=6, margin=8); left.set_size_request(230, -1)
search = Gtk.SearchEntry(placeholder_text="Person suchen (Enter)"); left.add(search)
search.connect("activate", lambda e: refresh_people(e.get_text().strip()))
people = Gtk.ListBox(); people.add(person("", "Öffentliche Lounge")); people.connect("row-selected", open_chat)
ps = Gtk.ScrolledWindow(); ps.add(people); left.pack_start(ps, True, True, 0)
account = Gtk.Button(label="Konto löschen / abmelden" if me.get("id") else "Konto erstellen"); account.connect("clicked", identity); left.add(account)
imp = Gtk.Button(label="Reader-Konto übernehmen"); imp.connect("clicked", import_account); left.add(imp)
root.add(left)
right = Gtk.Box(orientation=1, spacing=6, margin=8)
head = Gtk.Box(spacing=6); heading = Gtk.Label(xalign=0); head.pack_start(heading, True, True, 0)
remove = Gtk.Button(label="Kontakt ausblenden", no_show_all=True); remove.connect("clicked", hide_contact); head.add(remove)
wipe = Gtk.Button(label="Chat löschen", no_show_all=True); wipe.connect("clicked", delete_chat); head.add(wipe); right.add(head)
scroll = Gtk.ScrolledWindow(); messages = Gtk.Box(orientation=1, spacing=8, margin=6); scroll.add(messages); right.pack_start(scroll, True, True, 0)
status = Gtk.Label(xalign=0, ellipsize=3); right.add(status)
box = Gtk.Box(spacing=6)
attach = Gtk.Button(label="Bild", no_show_all=True); attach.connect("clicked", pick); box.add(attach)
entry = Gtk.Entry(placeholder_text="Nachricht …"); entry.connect("activate", lambda _: send()); box.pack_start(entry, True, True, 0)
b = Gtk.Button(label="Senden"); b.connect("clicked", lambda _: send()); box.add(b); right.add(box)
root.pack_start(right, True, True, 0); win.add(root); win.show_all()
people.select_row(people.get_row_at_index(0)); refresh_people()
GLib.timeout_add_seconds(12, sync)
Gtk.main()
