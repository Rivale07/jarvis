"""Kleiner lokaler MCP Server mit den eigenen Werkzeugen von Jarvis. Claude Code startet ihn selbst.

Bewusst ohne Zusatzpaket: Das Protokoll ist hier nur JSON Zeilen ueber stdin und stdout
(initialize, tools/list, tools/call). Fehler gehen an Claude zurueck, nie ein Absturz.
"""

import json
import sys
import traceback

from backend.werkzeuge import wetter

WERKZEUGE = {
    "wetter": {
        "beschreibung": (
            "Wetter und Vorhersage für einen Ort (Open-Meteo, in der Schweiz mit dem Modell von MeteoSchweiz). "
            "Liefert das Wetter jetzt, die nächsten 36 Stunden in 3-Stunden-Schritten und pro Tag Höchst- und "
            "Tiefstwert, Niederschlag und Wind. Für alle Fragen zum Wetter, auch indirekte wie 'Brauch ich "
            "morgen eine Jacke?' oder 'Kann ich am Samstag velofahren?'. Ohne Ort gilt der Wohnort des Nutzers."),
        "schema": {
            "type": "object",
            "properties": {
                "ort": {"type": "string", "description": "Ortsname, z. B. 'Zürich'. Leer lassen für den Wohnort."},
                "tage": {"type": "integer", "description": "Wie viele Tage Vorhersage, 1 bis 14. Standard 3.",
                         "minimum": 1, "maximum": 14},
            },
        },
        "aufruf": lambda a: wetter.abfragen(a.get("ort", ""), a.get("tage", 3)),
    },
}


def _antwort(nr, ergebnis=None, fehler=None) -> None:
    nachricht = {"jsonrpc": "2.0", "id": nr}
    if fehler is not None:
        nachricht["error"] = {"code": -32601, "message": fehler}
    else:
        nachricht["result"] = ergebnis
    sys.stdout.write(json.dumps(nachricht, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _bearbeiten(n: dict) -> None:
    methode, nr = n.get("method"), n.get("id")
    if nr is None:
        return                       # Benachrichtigung, z. B. notifications/initialized
    if methode == "initialize":
        _antwort(nr, {"protocolVersion": n.get("params", {}).get("protocolVersion", "2025-06-18"),
                      "capabilities": {"tools": {}},
                      "serverInfo": {"name": "jarvis", "version": "1.0"}})
    elif methode == "tools/list":
        _antwort(nr, {"tools": [{"name": name, "description": w["beschreibung"], "inputSchema": w["schema"]}
                                for name, w in WERKZEUGE.items()]})
    elif methode == "tools/call":
        p = n.get("params", {})
        w = WERKZEUGE.get(p.get("name"))
        if w is None:
            _antwort(nr, {"content": [{"type": "text", "text": f"Unbekanntes Werkzeug {p.get('name')}"}],
                          "isError": True})
            return
        try:
            text, fehler = w["aufruf"](p.get("arguments") or {}), False
        except Exception as e:
            text, fehler = f"Fehler: {type(e).__name__}: {e}", True
        _antwort(nr, {"content": [{"type": "text", "text": text}], "isError": fehler})
    elif methode == "ping":
        _antwort(nr, {})
    else:
        _antwort(nr, fehler=f"Unbekannt: {methode}")


def main() -> None:
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for zeile in sys.stdin:
        if not zeile.strip():
            continue
        try:
            _bearbeiten(json.loads(zeile))
        except Exception:
            traceback.print_exc(file=sys.stderr)


if __name__ == "__main__":
    main()
