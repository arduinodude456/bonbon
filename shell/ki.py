"""KI fuers Intranet: llama.cpp + kleine Modelle. Ohne Oberflaeche, "python3 ki.py install <Modell>" laedt."""
import glob, http.client, json, os, shutil, subprocess, sys, tarfile, urllib.request

HOME = os.path.expanduser("~/.local/share/bonbon/ki")
PORT = 8890
HF = "https://huggingface.co/unsloth/%s/resolve/main/%s"
MODELS = {  # Name -> (Repo, Datei)
    "Qwen 3.5 2B (beste Antworten, 1,4 GB)": ("Qwen3.5-2B-GGUF", "Qwen3.5-2B-Q4_K_M.gguf"),
    "Qwen 3.5 0.8B (am schnellsten, 0,6 GB)": ("Qwen3.5-0.8B-GGUF", "Qwen3.5-0.8B-Q4_K_M.gguf"),
    "Gemma 3 1B (schnell, 0,8 GB)": ("gemma-3-1b-it-GGUF", "gemma-3-1b-it-Q4_K_M.gguf"),
}
proc = None

def model_path(name): return os.path.join(HOME, MODELS[name][1])
def server(): return next(iter(glob.glob(HOME + "/llama*/**/llama-server", recursive=True)), None)
def installed(name): return bool(server()) and os.path.isfile(model_path(name))

def fetch(url, target):
    if os.path.isfile(target): return
    if subprocess.run(["wget", "-c", "--tries=20", "--progress=dot:giga", "-O", target + ".teil", url]).returncode:
        sys.exit("Download fehlgeschlagen")
    os.replace(target + ".teil", target)

def unpack(tar):
    with tarfile.open(tar) as t: t.extractall(HOME, filter="data")

def take(name, gguf, tar=None):
    """Dateien vom USB-Stick uebernehmen, ganz ohne Internet"""
    os.makedirs(HOME, exist_ok=True)
    if tar: print("Entpacke llama.cpp", flush=True); unpack(tar)
    if not server(): sys.exit("Das ist nicht das Linux-Archiv von llama.cpp")
    print("Kopiere Modell", flush=True)
    shutil.copyfile(gguf, model_path(name) + ".teil"); os.replace(model_path(name) + ".teil", model_path(name))

def install(name):
    os.makedirs(HOME, exist_ok=True)
    if not server():
        with urllib.request.urlopen("https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10", timeout=60) as r:
            url = next(a["browser_download_url"] for rel in json.load(r) for a in rel["assets"]
                       if a["name"].endswith("-bin-ubuntu-x64.tar.gz"))
        tar = os.path.join(HOME, os.path.basename(url)); fetch(url, tar)
        unpack(tar); os.remove(tar)
    fetch(HF % (MODELS[name][0], MODELS[name][1]), model_path(name))
    print("KI ist bereit")

def start(name):
    global proc
    stop()
    exe = server()
    proc = subprocess.Popen([exe, "-m", model_path(name), "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-np", "1"],
        env=dict(os.environ, LD_LIBRARY_PATH=os.path.dirname(exe)), stdout=open("/tmp/bonbon-ki.log", "wb"), stderr=subprocess.STDOUT)

def stop():
    global proc
    if proc:
        proc.terminate()
        try: proc.wait(5)
        except subprocess.TimeoutExpired: proc.kill()
        proc = None

# ---- Webseite ----
def fail(h, code, text):
    body = text.encode()
    h.send_response(code); h.send_header("Content-Type", "text/plain; charset=utf-8"); h.send_header("Content-Length", str(len(body)))
    h.send_header("Connection", "close"); h.end_headers(); h.wfile.write(body)

def get(h):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ki.html"), "rb") as f: body = f.read()
    h.send_response(200); h.send_header("Content-Type", "text/html; charset=utf-8"); h.send_header("Content-Length", str(len(body)))
    h.send_header("Connection", "close"); h.end_headers()
    if h.command != "HEAD": h.wfile.write(body)

def post(h):
    """Chat an llama-server weiterreichen, Antwort Stueck fuer Stueck zurueck"""
    try:
        size = int(h.headers.get("Content-Length", 0))
        if not 0 < size <= 40000: return fail(h, 413, "Die Nachricht ist zu lang. Beginne einen neuen Chat.")
        msgs = [{"role": m["role"], "content": str(m["content"])} for m in json.loads(h.rfile.read(size))["messages"]
                if m["role"] in ("user", "assistant")][-8:]
    except (ValueError, KeyError, TypeError): return fail(h, 400, "Ungültige Anfrage.")
    system = {"role": "system", "content": "Du bist Bonbon KI, ein hilfreicher Assistent. Antworte knapp und in der Sprache der Frage."}
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=600)
    try:
        c.request("POST", "/v1/chat/completions", json.dumps({"messages": [system] + msgs, "stream": True, "max_tokens": 700,
            "chat_template_kwargs": {"enable_thinking": False}}), {"Content-Type": "application/json"})
        r = c.getresponse()
        if r.status == 503: return fail(h, 503, "Das Modell lädt noch. Versuch es gleich noch einmal.")
        if r.status != 200: return fail(h, 502, "Die KI konnte nicht antworten. Beginne einen neuen Chat.")
        h.send_response(200); h.send_header("Content-Type", "text/event-stream"); h.send_header("Cache-Control", "no-store")
        h.send_header("Connection", "close"); h.end_headers()
        while line := r.readline(): h.wfile.write(line); h.wfile.flush()
    except (BrokenPipeError, ConnectionResetError): pass       # Stopp gedrueckt
    except OSError: fail(h, 503, "Die KI läuft gerade nicht.")
    finally: c.close()

if __name__ == "__main__":
    if sys.argv[1] == "install": install(sys.argv[2])
    elif sys.argv[1] == "take": take(*sys.argv[2:])
