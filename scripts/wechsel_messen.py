"""Misst, warum Haiku direkt nach Sonnet langsamer ist (Punkt 8 vom 2026-11-30). Baut nichts um.

Stellt im echten Claude Prozess abwechselnd Fragen und schreibt pro Frage auf:
Zeit bis zum ersten Wort und was Claude als Nutzung meldet (wie viel vom Gespraech aus dem
Zwischenspeicher kam und wie viel neu gelesen werden musste).

  .\\.venv\\Scripts\\python.exe -m scripts.wechsel_messen
"""

import json
import sys
import time

from backend.brain.claude_code import _ClaudeProzess

ABLAUF = [
    ("haiku", "Kurzer Systemtest, antworte nur mit OK."),
    ("haiku", "Kurzer Systemtest, antworte nur mit OK."),
    ("haiku", "Was ist die Hauptstadt von Kanada?"),
    ("haiku", "Wie viel ist 17 mal 23?"),
    ("sonnet", "Erklär mir ausführlich, wie die Huffman-Codierung funktioniert."),
    ("haiku", "Was ist die Hauptstadt von Spanien?"),
    ("haiku", "Wie viel ist 12 mal 12?"),
    ("sonnet", "Warum ist der Himmel blau? Zwei Sätze."),
    ("haiku", "Was ist die Hauptstadt von Italien?"),
    ("haiku", "Wofür steht DNS?"),
]


def fragen(p: _ClaudeProzess, modell: str, text: str) -> dict:
    """Wie _ClaudeProzess.fragen, behaelt aber das Ergebnis mit der Nutzung."""
    p._modell_setzen(modell)
    t = time.perf_counter()
    p.proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}},
                                  ensure_ascii=False) + "\n")
    p.proc.stdin.flush()
    erstes, laenge = None, 0
    while True:
        e = p.ereignisse.get()
        if e is None:
            raise RuntimeError("Claude Prozess beendet")
        if e.get("type") == "stream_event":
            d = e.get("event", {}).get("delta", {})
            if d.get("type") == "text_delta":
                erstes = erstes or time.perf_counter() - t
                laenge += len(d.get("text", ""))
        elif e.get("type") == "result":
            u = e.get("usage", {})
            return {"modell": modell, "frage": text[:45], "erstes": erstes, "zeichen": laenge,
                    "neu": u.get("input_tokens", 0), "gelesen": u.get("cache_read_input_tokens", 0),
                    "geschrieben": u.get("cache_creation_input_tokens", 0)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = _ClaudeProzess("haiku")
    print("| Modell | Frage | erstes Wort | Antwort Zeichen | aus Zwischenspeicher | neu in Zwischenspeicher | ohne |")
    print("|---|---|---|---|---|---|---|")
    for modell, text in ABLAUF:
        r = fragen(p, modell, text)
        print(f"| {r['modell']} | {r['frage']} | {r['erstes']:.2f} s | {r['zeichen']} | {r['gelesen']} | "
              f"{r['geschrieben']} | {r['neu']} |")
    p.beenden()


if __name__ == "__main__":
    main()
