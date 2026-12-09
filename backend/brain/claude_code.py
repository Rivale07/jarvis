"""Gehirn ueber Claude Code im Headless Betrieb, mit dem eingeloggten Abo.

Ein Prozess bleibt dauerhaft offen, statt pro Frage neu zu starten.
Fragen gehen als JSON Zeilen hinein, die Antwort kommt Stueck fuer Stueck
als JSON Zeilen heraus. Der Prozess merkt sich das Gespraech.

Werkzeuge: nur die aus config.GEHIRN_WERKZEUGE (Schritt 8: WebSearch und WebFetch, beide nur
lesend), alles andere wird ohne Rueckfrage abgelehnt. Keine MCP Server, keine Einstellungen von aussen.
"""

import atexit
import json
import os
import queue
import shutil
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from backend import config, persona

_prozess = None
_prozess_lock = threading.Lock()
_bei_werkzeug = None          # wird aufgerufen, wenn Claude ein Werkzeug benutzt (Name, Eingaben)


def bei_werkzeug(aufruf) -> None:
    global _bei_werkzeug
    _bei_werkzeug = aufruf


def _mcp_config() -> str:
    """Der eigene MCP Server (backend/werkzeuge/mcp_server.py) als JSON fuer --mcp-config."""
    from pathlib import Path
    import sys
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe" and python.with_name("python.exe").exists():
        python = python.with_name("python.exe")     # braucht stdin und stdout
    wurzel = Path(__file__).resolve().parent.parent.parent
    return json.dumps({"mcpServers": {"jarvis": {
        "type": "stdio", "command": str(python), "args": ["-m", "backend.werkzeuge.mcp_server"],
        "env": {"PYTHONPATH": str(wurzel), "PYTHONIOENCODING": "utf-8"}}}})


class _ClaudeProzess:
    def __init__(self, modell: str):
        self.modell = modell
        self.ereignisse: queue.Queue = queue.Queue()
        self.fehlertext: list[str] = []
        self.frage_lock = threading.Lock()

        befehl = [
            shutil.which("claude") or "claude", "-p",
            "--input-format", "stream-json",
            "--output-format", "stream-json", "--verbose",
            "--include-partial-messages",
            "--model", modell,
            "--system-prompt", persona.systemprompt(),
            # Nur diese Werkzeuge gibt es ueberhaupt, und nur sie sind erlaubt. Alles, was sonst
            # eine Rueckfrage braeuchte, wird abgelehnt (es gibt niemanden, der antwortet).
            # Read, Grep und Glob stehen bewusst NICHT in --allowedTools: "Read" dort erlaubte in der
            # Probe jede Datei (auch privat/persona.md). Ohne Freigabe gelten sie nur in den
            # Arbeitsordnern: cwd (Gedaechtnis) und --add-dir (Notizen).
            "--tools", ",".join(config.GEHIRN_WERKZEUGE + config.GEHIRN_LESE_WERKZEUGE),
            "--allowedTools", " ".join(config.GEHIRN_WERKZEUGE + config.GEHIRN_EIGENE_WERKZEUGE),
            "--add-dir", str(config.NOTIZEN_ORDNER),
            "--permission-prompts", "none",
            "--mcp-config", _mcp_config(),  # nur der eigene Server (Wetter)
            "--strict-mcp-config",         # keine anderen MCP Server
            "--setting-sources", "",       # keine Einstellungen, Hooks oder Plugins von aussen
            "--no-session-persistence",    # nichts auf die Platte schreiben
            "--exclude-dynamic-system-prompt-sections",   # keine Angaben zu Ordner und Projekt
        ]
        umgebung = dict(os.environ)
        # Das Gedaechtnis von Claude Code gehoert zur Entwicklung, nicht zu Jarvis
        umgebung["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        # Sicherstellen, dass das Abo verwendet wird und nie ein API Key
        umgebung.pop("ANTHROPIC_API_KEY", None)
        umgebung.pop("ANTHROPIC_AUTH_TOKEN", None)

        # Arbeitsordner ist das Gedaechtnis: nur dort (und in den Notizen) darf Claude lesen
        Path(config.GEDAECHTNIS_ORDNER).mkdir(parents=True, exist_ok=True)
        Path(config.NOTIZEN_ORDNER).mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            befehl, cwd=config.GEDAECHTNIS_ORDNER, env=umgebung,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Thread(target=self._lesen, daemon=True).start()
        threading.Thread(target=self._fehler_lesen, daemon=True).start()

    def _lesen(self) -> None:
        for zeile in self.proc.stdout:
            zeile = zeile.strip()
            if not zeile:
                continue
            try:
                self.ereignisse.put(json.loads(zeile))
            except json.JSONDecodeError:
                continue
        self.ereignisse.put(None)   # Prozess ist zu

    def _fehler_lesen(self) -> None:
        for zeile in self.proc.stderr:
            self.fehlertext.append(zeile.rstrip())
            del self.fehlertext[:-20]

    def laeuft(self) -> bool:
        return self.proc.poll() is None

    def beenden(self) -> None:
        if self.laeuft():
            self.proc.kill()

    def _modell_setzen(self, modell: str) -> None:
        """Wechselt das Modell im laufenden Prozess, das Gespraech bleibt erhalten.
        Probe 2026-11-23: Wechsel sofort, Haiku danach 0,80 statt 0,75 s bis zum ersten Wort."""
        if modell == self.modell:
            return
        befehl = {"type": "control_request", "request_id": f"modell_{id(self)}_{time.time()}",
                  "request": {"subtype": "set_model", "model": modell}}
        self.proc.stdin.write(json.dumps(befehl) + "\n")
        self.proc.stdin.flush()
        self.modell = modell

    def fragen(self, text: str, modell: str | None = None) -> Iterator[str]:
        with self.frage_lock:
            if modell:
                self._modell_setzen(modell)   # Claude liest der Reihe nach, also gilt es fuer diese Frage
            nachricht = {"type": "user", "message": {"role": "user", "content": text}}
            self.proc.stdin.write(json.dumps(nachricht, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            fertig = False
            try:
                while True:
                    ereignis = self.ereignisse.get()
                    if ereignis is None:
                        fertig = True
                        raise RuntimeError("Claude Prozess wurde beendet: "
                                           + " | ".join(self.fehlertext[-5:]))
                    typ = ereignis.get("type")
                    if typ == "stream_event":
                        e = ereignis.get("event", {})
                        delta = e.get("delta", {})
                        if e.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
                            yield delta.get("text", "")
                    elif typ == "assistant" and _bei_werkzeug is not None:
                        # Ganze Nachricht von Claude, kommt kurz bevor ein Werkzeug laeuft
                        for teil in ereignis.get("message", {}).get("content", []):
                            if isinstance(teil, dict) and teil.get("type") == "tool_use":
                                try:
                                    _bei_werkzeug(teil.get("name", ""), teil.get("input") or {})
                                except Exception as fehler:
                                    print(f"Gehirn: Werkzeug Meldung fehlgeschlagen ({fehler})")
                    elif typ == "result":
                        fertig = True
                        if ereignis.get("is_error"):
                            raise RuntimeError(f"Claude meldet einen Fehler: {ereignis.get('result')}")
                        return
            finally:
                # Wurde mittendrin abgebrochen (Unterbrechen): Claude sofort stoppen
                # (Probe: Antwort nach 0,04 s zu) und den Rest noch abholen,
                # sonst landet er bei der naechsten Frage.
                if not fertig and self.laeuft():
                    abbruch = {"type": "control_request", "request_id": f"abbruch_{id(self)}_{time.time()}",
                               "request": {"subtype": "interrupt"}}
                    try:
                        self.proc.stdin.write(json.dumps(abbruch) + "\n")
                        self.proc.stdin.flush()
                    except OSError:
                        pass
                while not fertig:
                    ereignis = self.ereignisse.get()
                    fertig = ereignis is None or ereignis.get("type") == "result"


@atexit.register
def _aufraeumen() -> None:
    """Beim Beenden von Jarvis auch den Claude Prozess schliessen."""
    if _prozess is not None:
        _prozess.beenden()


def _hole(modell: str) -> _ClaudeProzess:
    """Ein Prozess fuer alle Modelle. Gewechselt wird per set_model, nicht per Neustart,
    damit alle Gehirne dasselbe Gespraech teilen."""
    global _prozess
    with _prozess_lock:
        if _prozess is None or not _prozess.laeuft():
            if _prozess is not None:
                _prozess.beenden()
            _prozess = _ClaudeProzess(modell)
        return _prozess


_AUFWAERM_TEXT = "Kurzer Systemtest beim Start, keine echte Frage. Antworte nur mit: OK"
_aufwaerm_lock = threading.Lock()


def _aufwaermen(prozess: _ClaudeProzess, modell: str) -> None:
    """Schickt ein paar kurze Fragen vorab. Die ersten Antworten einer Sitzung sind
    deutlich langsamer (gemessen 3,9 s, dann 2 s, dann 1 s). Echte Fragen warten
    so lange, bis das Aufwaermen fertig ist. Runden pro Modell in config.AUFWAERM_RUNDEN."""
    with _aufwaerm_lock:     # mehrere Modelle der Reihe nach, in der Reihenfolge der Aufrufe
        for _ in range(config.AUFWAERM_RUNDEN.get(modell, 1)):
            try:
                for _stueck in prozess.fragen(_AUFWAERM_TEXT, modell):
                    pass
            except Exception as fehler:
                print(f"Gehirn: Aufwaermen {modell} fehlgeschlagen ({fehler})")
                return


def vorbereiten(modell: str) -> None:
    """Startet den Prozess schon vorab und waermt das Modell im Hintergrund auf,
    damit die ersten Fragen nicht warten muessen. Fuer jedes Gehirn einmal aufrufen."""
    prozess = _hole(modell)
    threading.Thread(target=_aufwaermen, args=(prozess, modell), daemon=True).start()
    time.sleep(0.05)         # damit die Reihenfolge der Aufrufe auch die Reihenfolge beim Aufwaermen ist


def fragen(text: str, modell: str) -> Iterator[str]:
    yield from _hole(modell).fragen(text, modell)


def neu_starten() -> None:
    """9a: Beendet den Claude Prozess. Der naechste vorbereiten() oder fragen() startet ihn neu, mit frisch
    gelesenem Systemprompt (die Persona geht nur beim Start mit). Das bisherige Gespraech ist danach weg."""
    global _prozess
    with _prozess_lock:
        alt, _prozess = _prozess, None
    if alt is not None:
        alt.beenden()
