"""Einstellungen (9a): was Oliver in der App einstellt, in einer eigenen Datei, nicht im Code.

config.py liefert nur die Standardwerte (EINSTELLUNGEN_STANDARD). Die Datei
data/einstellungen.json (nie im Repository) haelt nur, was Oliver geaendert hat. Fehlt sie oder
ist sie kaputt, gelten die Standardwerte.

Was sofort wirken kann, wirkt sofort (anwenden). Wo ein Neustart von Jarvis noetig ist, steht das
in NEUSTART und die App zeigt es daneben an.
"""

import json
import threading
from pathlib import Path

from backend import config, protokoll

_lock = threading.Lock()
_werte: dict = {}
_beim_aendern: list = []          # Aufrufe (schluessel, wert), z. B. Tasten neu einrichten

# Grenzen, damit aus der App nichts Unsinniges kommt. Zahl: (kleinster, groesster), Liste: erlaubte Werte
GRENZEN = {
    "startansicht": ["tray", "gross", "leiste"],
    "leiste_oben": bool,
    "getippt_leise": bool,
    "hologramm": bool,
    "fps": (0, 240),                # 0 = wie der Bildschirm, sonst 10 bis 240 (9b)
    "schriftgroesse": (70, 200),
    "taste_app": str,
    "taste_zuhoeren": str,
    "wakeword": bool,
    "folgefrage_s": (0, 30),
    "modell_getippt": ["auto", "haiku", "sonnet", "opus"],
    "stimme_tempo": (0.5, 2.0),
    "stimme_lautstaerke": (0.1, 1.0),
    "autostart": bool,
    "protokoll_tage": (config.PROTOKOLL_TAGE_MIN, 3650),
}
# Diese wirken erst nach einem Neustart von Jarvis (alles andere sofort)
NEUSTART: set[str] = {"taste_app"}


def datei() -> Path:
    return Path(config.EINSTELLUNGEN_DATEI)


def laden() -> dict:
    """Liest die Datei (beim Start). Unbekanntes und Ungueltiges wird ignoriert."""
    global _werte
    gelesen = {}
    try:
        gelesen = json.loads(datei().read_text(encoding="utf-8"))
        if not isinstance(gelesen, dict):
            gelesen = {}
    except FileNotFoundError:
        pass
    except Exception as fehler:
        print(f"Einstellungen: Datei nicht lesbar, Standardwerte ({fehler})")
    with _lock:
        _werte = {k: v for k, v in gelesen.items() if k in config.EINSTELLUNGEN_STANDARD and _gueltig(k, v)}
    return alle()


def alle() -> dict:
    """Alle Werte: Standard aus config.py, darueber was Oliver geaendert hat."""
    with _lock:
        return {**config.EINSTELLUNGEN_STANDARD, **_werte}


def wert(schluessel: str):
    with _lock:
        return _werte.get(schluessel, config.EINSTELLUNGEN_STANDARD.get(schluessel))


def _gueltig(schluessel: str, wert) -> bool:
    grenze = GRENZEN.get(schluessel)
    if grenze is bool:
        return isinstance(wert, bool)
    if grenze is str:
        return isinstance(wert, str) and 0 < len(wert) < 60
    if isinstance(grenze, list):
        return wert in grenze
    if isinstance(grenze, tuple):
        if not isinstance(wert, (int, float)) or isinstance(wert, bool):
            return False
        if schluessel == "fps" and 0 < wert < 10:
            return False
        return grenze[0] <= wert <= grenze[1]
    return False


def setzen(schluessel: str, neu) -> tuple[bool, str]:
    """Aendert einen Wert, speichert die Datei und wendet ihn an. Gibt (ok, Meldung) zurueck."""
    if schluessel not in config.EINSTELLUNGEN_STANDARD:
        return False, f"Unbekannte Einstellung: {schluessel}"
    if not _gueltig(schluessel, neu):
        return False, f"Ungültiger Wert für {schluessel}: {neu!r}"
    with _lock:
        alt = _werte.get(schluessel, config.EINSTELLUNGEN_STANDARD[schluessel])
        if neu == config.EINSTELLUNGEN_STANDARD[schluessel]:
            _werte.pop(schluessel, None)       # Standard: nicht in der Datei
        else:
            _werte[schluessel] = neu
        inhalt = dict(_werte)
    try:
        datei().parent.mkdir(parents=True, exist_ok=True)
        vorlaeufig = datei().with_suffix(".tmp")
        vorlaeufig.write_text(json.dumps(inhalt, ensure_ascii=False, indent=2), encoding="utf-8")
        vorlaeufig.replace(datei())
    except OSError as fehler:
        return False, f"Nicht gespeichert: {fehler}"
    if alt != neu:
        protokoll.eintrag("Code", f"Einstellung {schluessel}: {alt!r} → {neu!r}")
        anwenden(schluessel)
    return True, "Wirkt nach einem Neustart von Jarvis." if schluessel in NEUSTART else "Gespeichert."


def beim_aendern(aufruf) -> None:
    """aufruf(schluessel, wert) bekommt jede Aenderung, nachdem sie gespeichert ist."""
    _beim_aendern.append(aufruf)


def anwenden(schluessel: str | None = None) -> None:
    """Setzt die Werte, die sofort wirken. Ohne schluessel alle (beim Start)."""
    werte = alle()
    for k in ([schluessel] if schluessel else list(werte)):
        v = werte[k]
        if k == "folgefrage_s":
            config.FOLGEFRAGE_S = v
        elif k == "stimme_tempo" or k == "stimme_lautstaerke":
            from backend import tts
            tts.einstellen(tempo=werte["stimme_tempo"], lautstaerke=werte["stimme_lautstaerke"])
        elif k == "protokoll_tage":
            config.PROTOKOLL_TAGE = max(config.PROTOKOLL_TAGE_MIN, int(v))
        elif k == "autostart" and schluessel and v != autostart_an():
            autostart_setzen(v)      # nur bei einer Aenderung aus der App, nie beim Start
        if schluessel:
            for aufruf in _beim_aendern:
                try:
                    aufruf(k, v)
                except Exception as fehler:
                    print(f"Einstellungen: {k} nicht angewendet ({fehler})")


# ---------------------------------------------------------------- Autostart

def _autostart_lnk() -> Path:
    import os
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Jarvis.lnk"


def autostart_an() -> bool:
    """Ob die Verknuepfung im Autostart Ordner liegt (die Wahrheit ist die Datei, nicht die Einstellung)."""
    return _autostart_lnk().exists()


def autostart_setzen(an: bool) -> tuple[bool, str]:
    """Legt die Verknuepfung im Autostart Ordner an oder loescht sie, mit den bestehenden Skripten."""
    import subprocess
    skript = Path(__file__).resolve().parent.parent / "scripts" / ("autostart_an.ps1" if an else "autostart_aus.ps1")
    try:
        aus = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(skript)],
                             capture_output=True, text=True, timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as fehler:
        return False, str(fehler)
    ok = autostart_an() == an
    protokoll.eintrag("Code", f"Autostart {'an' if an else 'aus'}: {'ok' if ok else 'FEHLER ' + aus.stderr.strip()[:200]}")
    return ok, "Gespeichert." if ok else f"Fehler: {(aus.stderr or aus.stdout).strip()[:200]}"
