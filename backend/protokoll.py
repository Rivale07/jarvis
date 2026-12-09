"""Ablaufprotokoll: haelt alles fest, was bei einem Gespraech passiert, damit Fehler nachvollziehbar sind.

Eine Datei pro Tag in data/protokoll/JJJJ-MM-TT.txt (nie im Repository), Dateien aelter als
PROTOKOLL_TAGE (mindestens 90) werden beim Start geloescht. Jede Zeile:

    14:03:12.4  #0042  Haiku     Abgabe an Sonnet

Uhrzeit auf die Zehntelsekunde, Nummer der Frage (alles, was zu einer Frage gehoert, hat dieselbe
Nummer, auch wenn der Schreiber erst spaeter dran ist), wer es war, was. Live anschauen: Tray Menue
"Ablaufprotokoll live" (oeffnet ein Konsolenfenster, das mitlaeuft).

Wer: Ohr (Mikro, Wake Word, Erkennung), Code (Ablauf), Haiku, Sonnet, Stimme, Schreiber.
"""

import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

from backend import config

_lock = threading.Lock()
_nr = 0
letzte: deque = deque(maxlen=3000)      # (zeit, nr, wer, was), fuer den Ablauftest


def ordner() -> Path:
    return Path(config.PROTOKOLL_ORDNER)


def datei(tag: datetime | None = None) -> Path:
    return ordner() / f"{(tag or datetime.now()):%Y-%m-%d}.txt"


def aufraeumen(tage: int | None = None) -> None:
    """Loescht Tage, die aelter als PROTOKOLL_TAGE sind (oder tage aus den Einstellungen).
    Nie weniger als PROTOKOLL_TAGE_MIN (90), Olivers Vorgabe 9a: er schickt die Protokolle
    nach einer Weile Alltag gesammelt zum Auswerten."""
    tage = max(config.PROTOKOLL_TAGE_MIN, int(tage or config.PROTOKOLL_TAGE))
    grenze = datetime.now() - timedelta(days=tage)
    for p in ordner().glob("????-??-??.txt"):
        try:
            if datetime.strptime(p.stem, "%Y-%m-%d") < grenze:
                p.unlink()
        except (ValueError, OSError):
            pass


def neue_frage() -> int:
    """Eine neue Frage beginnt (Ausloeser oder naechste Runde im Gespraech). Gibt ihre Nummer zurueck."""
    global _nr
    with _lock:
        _nr += 1
        return _nr


def nummer() -> int:
    return _nr


def eintrag(wer: str, was: str, nr: int | None = None) -> None:
    """Schreibt eine Zeile. Mehrzeiliges wird zu einer Zeile (Zeilenumbrueche als ' ⏎ ')."""
    jetzt = datetime.now()
    nr = _nr if nr is None else nr
    text = " ⏎ ".join(t.strip() for t in str(was).strip().splitlines() if t.strip())
    zeile = f"{jetzt:%H:%M:%S}.{jetzt.microsecond // 100000}  #{nr:04d}  {wer:<9} {text}\n"
    with _lock:
        letzte.append((time.perf_counter(), nr, wer, text))
        if not config.PROTOKOLL_AN:
            return
        try:
            ordner().mkdir(parents=True, exist_ok=True)
            with open(datei(jetzt), "a", encoding="utf-8") as f:
                f.write(zeile)
        except OSError:
            pass


def live_oeffnen() -> None:
    """Oeffnet ein Konsolenfenster, das die heutige Datei live mitzeigt (wie frueher das cmd Fenster)."""
    import subprocess
    pfad = datei()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.touch(exist_ok=True)
    befehl = (f"$Host.UI.RawUI.WindowTitle = 'Jarvis Ablaufprotokoll'; "
              f"Get-Content -LiteralPath '{pfad}' -Encoding utf8 -Tail 60 -Wait")
    subprocess.Popen(["powershell", "-NoProfile", "-NoExit", "-Command", befehl],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
