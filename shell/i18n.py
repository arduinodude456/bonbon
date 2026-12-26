"""Uebersetzungen: deutscher Text ist der Schluessel, lang/texte.txt enthaelt die Spalten"""
import json, os
LANGS = [("de", "Deutsch"), ("en", "English"), ("es", "Español"), ("eo", "Esperanto"), ("zh", "中文"), ("la", "Latina")]
def current():
    try:
        with open(os.path.expanduser("~/.config/bonbon/settings.json")) as f: return json.load(f).get("lang", "de")
    except (OSError, ValueError): return "de"
TEXTS = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang", "texte.txt"), encoding="utf-8") as f:
    for line in f:
        parts = line.rstrip("\n").split("|")
        if len(parts) == len(LANGS): TEXTS[parts[0]] = parts
LANG = current(); COL = next((i for i, (k, _) in enumerate(LANGS) if k == LANG), 0)
def tr(s): return TEXTS[s][COL] if s in TEXTS else s
