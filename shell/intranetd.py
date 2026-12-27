"""Intranet-Motor: USB-Verbindung zum ESP32, Proxy fuers Internet, Webserver fuer die eigenen Seiten"""
import asyncio, fcntl, gzip, html, mimetypes, os, socket, struct, subprocess, termios, threading, time, zlib, shutil
import http.client, posixpath, urllib.parse
import ki
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HELLO, CONFIG, OPEN, DATA, CLOSE, ACK, BAUD, SCAN, PING, STATUS, OPENED, TUN, IPPKT = range(1, 14)
WINDOW = 8192
WEB_PORT, PROXY_PORT = 8800, 8888
NET = "/usr/local/bin/bonbon-net"

def frame(t, i, p=b""):
    body = struct.pack("<BBH", t, i, len(p)) + p
    return b"\xa5\x5a" + body + struct.pack("<I", zlib.crc32(body))

class Link:
    def __init__(self, port, config, report):
        self.port, self.config, self.report = port, config, report
        self.loop = asyncio.new_event_loop(); self.buf = b""; self.streams = {}; self.nid = 0
        self.inflight = 0; self.waiting = {}; self.scan_cb = None; self.fd = None; self.servers = []
        self.ready = threading.Event(); self.error = None; self.tun = None; self.dns = "0.0.0.0"; self.version = b""; self.local = lambda host: None
    # ---- Serielle Schnittstelle ----
    def speed(self, baud):
        a = termios.tcgetattr(self.fd)
        a[0] = a[1] = a[3] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        a[4] = a[5] = getattr(termios, "B%d" % baud); a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(self.fd, termios.TCSANOW, a)
    def reset_board(self):
        try:
            rts, dtr = struct.pack("I", termios.TIOCM_RTS), struct.pack("I", termios.TIOCM_DTR)
            fcntl.ioctl(self.fd, termios.TIOCMBIC, dtr); fcntl.ioctl(self.fd, termios.TIOCMBIS, rts); time.sleep(0.1)
            fcntl.ioctl(self.fd, termios.TIOCMBIC, rts)
        except OSError: pass
    def raw(self, data):
        view = memoryview(data)
        while view:
            try: view = view[os.write(self.fd, view):]
            except BlockingIOError: time.sleep(0.002)
    def open(self):
        self.fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        self.speed(115200); self.reset_board()
        self.loop.add_reader(self.fd, self.readable)
    async def ask(self, t, p=b"", timeout=1.0):
        f = self.loop.create_future(); self.waiting[t] = f
        self.raw(frame(t, 0, p))
        try: return await asyncio.wait_for(f, timeout)
        except asyncio.TimeoutError: return None
        finally: self.waiting.pop(t, None)
    async def hello(self):
        for _ in range(8):
            if v := await self.ask(HELLO, timeout=0.5): self.version = v; return True
        return False
    async def handshake(self):
        await asyncio.sleep(1.0)
        if not await self.hello(): raise OSError("Der ESP32 antwortet nicht. Ist die Intranet-Firmware drauf?")
        for baud in (2000000, 921600):
            if not await self.ask(BAUD, struct.pack("<I", baud)): continue
            self.speed(baud); await asyncio.sleep(0.05)
            test = os.urandom(1000)
            if all([await self.ask(PING, test) == test for _ in range(4)]): self.baud = baud; break
            self.reset_board(); self.speed(115200); await asyncio.sleep(1.5); await self.hello()
        else: self.baud = 115200
        self.inflight = 0
        self.raw(frame(CONFIG, 0, b"".join(self.config.get(k, "").encode() + b"\0" for k in ("ap_ssid", "ap_pass", "sta_ssid", "sta_pass"))))
    def readable(self):
        try: self.buf += os.read(self.fd, 65536)
        except BlockingIOError: return
        except OSError as e: return self.fail("USB-Verbindung verloren: %s" % e)
        while True:
            i = self.buf.find(b"\xa5\x5a")
            if i < 0: self.buf = self.buf[-1:]; return
            self.buf = self.buf[i:]
            if len(self.buf) < 6: return
            t, sid, n = struct.unpack_from("<BBH", self.buf, 2)
            if n > 1024: self.buf = self.buf[2:]; continue
            if len(self.buf) < n + 10: return
            if zlib.crc32(self.buf[2:6 + n]) != struct.unpack_from("<I", self.buf, 6 + n)[0]: self.buf = self.buf[2:]; continue
            p = self.buf[6:6 + n]; self.buf = self.buf[n + 10:]
            self.got(t, sid, p)
    def got(self, t, sid, p):
        if t == ACK: self.inflight = max(0, self.inflight - struct.unpack("<H", p)[0])
        elif t in (HELLO, BAUD, PING):
            f = self.waiting.get(t)
            if f and not f.done(): f.set_result(p or True)
        elif t == STATUS:
            up, ip, clients, *dns = p.decode(errors="replace").split("|")
            if dns: self.dns = dns[0]
            self.report("status", (up == "1", ip, int(clients)))
        elif t == SCAN: self.report("scan", [x for x in p.decode(errors="replace").split("\n") if x])
        elif t == IPPKT:
            if self.tun is not None:
                try: os.write(self.tun, p)
                except OSError: pass
        elif t == OPEN: self.streams[sid] = asyncio.Queue(); self.loop.create_task(self.inbound(sid))
        elif sid in self.streams: self.streams[sid].put_nowait((t, p))
    # ---- Datenstroeme ----
    async def send(self, t, sid, p=b""):
        f = frame(t, sid, p); start = time.monotonic()
        while self.inflight and self.inflight + len(f) > WINDOW:
            await asyncio.sleep(0.001)
            if time.monotonic() - start > 8: self.inflight = 0     # Bestaetigung verloren
        self.inflight += len(f); self.raw(f)
    async def pipe(self, sid, reader, writer):
        q = self.streams[sid]
        async def up():
            while data := await reader.read(1024): await self.send(DATA, sid, data)
        async def down():
            while True:
                t, p = await q.get()
                if t == CLOSE: return
                if t == DATA: writer.write(p); await writer.drain()
        tasks = [self.loop.create_task(up()), self.loop.create_task(down())]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for x in tasks: x.cancel()
        if tasks[1] not in done: await self.send(CLOSE, sid)
        self.streams.pop(sid, None); writer.close()
    async def inbound(self, sid):
        """Jemand im eigenen WLAN ruft eine Seite auf"""
        try: r, w = await asyncio.open_connection("127.0.0.1", WEB_PORT)
        except OSError: await self.send(CLOSE, sid); return
        try: await self.pipe(sid, r, w)
        except (OSError, ConnectionError): self.streams.pop(sid, None)
    async def proxy(self, reader, writer):
        """Der PC will ins Internet"""
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            method, url, version = head.split(b"\r\n")[0].decode().split(" ", 2)
            if method == "CONNECT": host, _, port = url.rpartition(":"); first = b""
            else:
                u = urllib.parse.urlsplit(url); host, port = u.hostname, u.port or 80
                lines = [l for l in head.split(b"\r\n")[1:] if l and not l.lower().startswith((b"proxy-", b"connection:"))]
                path = (u.path or "/") + ("?" + u.query if u.query else "")
                first = b"\r\n".join([("%s %s %s" % (method, path, version)).encode()] + lines + [b"Connection: close", b"", b""])
            if method != "CONNECT" and self.local(host):
                # eigene Domain: auch auf diesem PC ohne Umweg erreichbar
                r, w = await asyncio.open_connection("127.0.0.1", WEB_PORT); w.write(first)
                async def body():       # POST-Inhalt (KI-Chat) nachreichen
                    while part := await reader.read(4096): w.write(part); await w.drain()
                up = self.loop.create_task(body())
                try:
                    while data := await r.read(16384): writer.write(data); await writer.drain()
                finally: up.cancel()
                w.close(); writer.close(); return
            for _ in range(200):
                if sum(1 for s in self.streams if s < 128) < 5: break
                await asyncio.sleep(0.1)
            self.nid = self.nid % 127 + 1; sid = self.nid; q = self.streams[sid] = asyncio.Queue()
            await self.send(OPEN, sid, host.encode() + b"\0" + str(port).encode())
            t, _p = await asyncio.wait_for(q.get(), 12)
            if t != OPENED:
                self.streams.pop(sid, None); writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n"); writer.close(); return
            if method == "CONNECT": writer.write(b"HTTP/1.1 200 OK\r\n\r\n")
            else:
                for i in range(0, len(first), 1024): await self.send(DATA, sid, first[i:i + 1024])
            await self.pipe(sid, reader, writer)
        except (OSError, ValueError, asyncio.IncompleteReadError, asyncio.TimeoutError, asyncio.LimitOverrunError): writer.close()
    # ---- Optional: echtes Internet fuer den ganzen PC ----
    async def tun_on(self):
        if self.tun is not None: return
        if self.version != b"Intranet2": return self.report("tun", "Erst die neue Firmware aufspielen.")
        if self.dns == "0.0.0.0": return self.report("tun", "Der ESP32 ist noch nicht im echten WLAN.")
        r = await self.loop.run_in_executor(None, lambda: subprocess.run(["sudo", "-n", NET, "up", self.dns], capture_output=True, text=True))
        if r.returncode: return self.report("tun", "Netzwerk ließ sich nicht einrichten: " + r.stderr.strip()[-80:])
        try:
            fd = os.open("/dev/net/tun", os.O_RDWR | os.O_NONBLOCK)
            fcntl.ioctl(fd, 0x400454ca, struct.pack("16sH22x", b"bonbon0", 0x1001))   # TUNSETIFF, IFF_TUN | IFF_NO_PI
        except OSError as e:
            subprocess.run(["sudo", "-n", NET, "down"]); return self.report("tun", "Netzwerk ließ sich nicht öffnen: %s" % e)
        self.tun = fd; self.queue = asyncio.Queue(32)
        self.raw(frame(TUN, 0, b"\1"))
        self.loop.add_reader(fd, self.tun_read); self.pump = self.loop.create_task(self.tun_send())
        self.report("tun", "Echtes Internet ist an.")
    def tun_read(self):
        try: p = os.read(self.tun, 2048)
        except OSError: return
        # nur IPv4; volle Warteschlange: Paket verwerfen, TCP bremst dann
        if p and p[0] >> 4 == 4 and len(p) <= 1024 and not self.queue.full(): self.queue.put_nowait(p)
    async def tun_send(self):
        while True: await self.send(IPPKT, 0, await self.queue.get())
    def tun_off(self):
        if self.tun is None: return
        self.loop.remove_reader(self.tun); self.pump.cancel(); os.close(self.tun); self.tun = None
        if self.fd is not None:
            try: self.raw(frame(TUN, 0, b"\0"))
            except OSError: pass
        subprocess.run(["sudo", "-n", NET, "down"], capture_output=True)
    def set_tun(self, on):
        if on: asyncio.run_coroutine_threadsafe(self.tun_on(), self.loop)
        else: self.loop.call_soon_threadsafe(self.tun_off)
    # ---- Start / Stopp ----
    async def main(self):
        self.open(); await self.handshake()
        self.servers = [await asyncio.start_server(self.proxy, "127.0.0.1", PROXY_PORT)]
    def fail(self, text):
        self.report("error", text); self.stop()
    def run(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.main()); self.ready.set(); self.report("ready", self.baud); self.loop.run_forever()
        except OSError as e: self.error = str(e); self.report("error", self.error)
        finally:
            for s in self.servers: s.close()
            self.tun_off()
            if self.fd is not None:
                self.loop.remove_reader(self.fd)
                try: self.speed(115200); self.reset_board()
                except (OSError, termios.error): pass
                os.close(self.fd); self.fd = None
    def start(self): self.thread = threading.Thread(target=self.run, daemon=True); self.thread.start()
    def stop(self):
        if self.loop.is_running(): self.loop.call_soon_threadsafe(self.loop.stop)
    def scan(self): self.loop.call_soon_threadsafe(self.raw, frame(SCAN, 0))

# ---- Webserver fuer die eigenen Seiten ----
class Web:
    def __init__(self, sites):
        self.sites = sites          # Liste: {domain, type: folder|zim, path}
        self.kiwix = {}
        web = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): web.get(self)
            do_HEAD = do_GET
            def do_POST(self):
                s = web.site(self.headers.get("Host", ""))
                if s and s["type"] == "ai" and self.path == "/api/chat": ki.post(self)
                else: ki.fail(self, 404, "Nicht gefunden.")
        ThreadingHTTPServer.daemon_threads = True
        self.server = ThreadingHTTPServer(("127.0.0.1", WEB_PORT), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
    def stop(self):
        self.server.shutdown(); self.server.server_close()
        for p, _ in self.kiwix.values(): p.terminate()
    def site(self, host):
        host = host.split(":")[0].lower().rstrip(".")
        for s in self.sites:
            d = s["domain"].lower()
            if host == d or host == "www." + d or "www." + host == d: return s
    def reply(self, h, code, body, kind="text/html; charset=utf-8", extra=()):
        zipped = len(body) > 500 and "gzip" in h.headers.get("Accept-Encoding", "") and any(k in kind for k in ("text", "javascript", "json", "xml", "svg"))
        if zipped: body = gzip.compress(body, 6)
        h.send_response(code); h.send_header("Content-Type", kind); h.send_header("Content-Length", str(len(body))); h.send_header("Connection", "close")
        if zipped: h.send_header("Content-Encoding", "gzip")
        for k, v in extra: h.send_header(k, v)
        h.end_headers()
        if h.command != "HEAD": h.wfile.write(body)
    def overview(self, h):
        links = "".join('<li><a href="http://%s/">%s</a></li>' % (html.escape(s["domain"]), html.escape(s["domain"])) for s in self.sites)
        self.reply(h, 200, ('<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Intranet</title>'
            '<body style="font:18px sans-serif;max-width:40em;margin:auto;padding:1em"><h1 style="color:#e83e8c">Intranet</h1><ul>%s</ul>' % (links or "<li>Noch keine Seiten</li>")).encode())
    def get(self, h):
        try:
            s = self.site(h.headers.get("Host", ""))
            if not s: return self.overview(h)
            if s["type"] == "ai": return ki.get(h)
            if s["type"] == "zim": return self.zim(h, s["path"])
            self.folder(h, s["path"])
        except (BrokenPipeError, ConnectionResetError): pass
    def folder(self, h, root):
        url = urllib.parse.urlsplit(h.path)
        rel = posixpath.normpath("/" + urllib.parse.unquote(url.path)).lstrip("/")
        p = os.path.join(root, rel)
        # wget speichert "seite?x=1" als Datei mit Fragezeichen
        if url.query:
            for q in (p + "?" + url.query, p + "?" + url.query + ".html", p + "?" + url.query + ".css"):
                if os.path.isfile(q): p = q; break
        if os.path.isdir(p):
            if not url.path.endswith("/"): return self.reply(h, 301, b"", extra=[("Location", url.path + "/")])
            p = os.path.join(p, "index.html")
        if not os.path.isfile(p) and os.path.isfile(p + ".html"): p += ".html"
        if not os.path.isfile(p): return self.reply(h, 404, b"<h1>404</h1><p>Diese Seite gibt es hier nicht.</p>")
        kind = mimetypes.guess_type(p.split("?")[0])[0] or ("text/html" if p.endswith(".html") else "application/octet-stream")
        if os.path.getsize(p) > 4_000_000:
            h.send_response(200); h.send_header("Content-Type", kind); h.send_header("Content-Length", str(os.path.getsize(p))); h.send_header("Connection", "close"); h.end_headers()
            if h.command != "HEAD":
                with open(p, "rb") as f: shutil.copyfileobj(f, h.wfile)
            return
        with open(p, "rb") as f: self.reply(h, 200, f.read(), kind, [("Cache-Control", "max-age=86400")])
    def zim(self, h, path):
        if path not in self.kiwix:
            if not shutil.which("kiwix-serve"): return self.reply(h, 503, b"kiwix-serve fehlt noch (wird nachinstalliert).")
            with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
            self.kiwix[path] = (subprocess.Popen(["kiwix-serve", "--address", "127.0.0.1", "--port", str(port), path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), port)
            time.sleep(1.5)
        c = http.client.HTTPConnection("127.0.0.1", self.kiwix[path][1], timeout=30)
        try:
            c.request("GET", h.path, headers={"Accept-Encoding": "identity"}); r = c.getresponse(); body = r.read()
        except OSError: return self.reply(h, 502, b"Archiv kann nicht gelesen werden.")
        extra = [(k, r.getheader(k)) for k in ("Location", "Cache-Control") if r.getheader(k)]
        self.reply(h, r.status, body, r.getheader("Content-Type", "text/html"), extra)
