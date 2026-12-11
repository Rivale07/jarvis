"""Limit und Anmeldung bei Claude (9b): aus den Fehlermeldungen von Claude Code erkennen, klar zeigen, einmal sagen.

Claude Code meldet ein volles Limit so (Protokoll 2026-12-06):
    You've hit your 5-hour limit · resets 5pm (Europe/Paris)
    You've hit your weekly limit · resets 12am (Europe/Paris)
und eine abgelaufene Anmeldung mit "authentication_error", "OAuth token has expired" oder "Please run /login".

Dann zeigt die App ein Band (grosse Ansicht und Leiste): beim Limit, ab wann es wieder geht, bei der Anmeldung die
Anleitung. Jarvis sagt es einmal mit einem festen Satz (lokal mit Piper, ohne Claude), danach nur noch als Text,
bis wieder eine Antwort geklappt hat.

Das Ablaufdatum der Anmeldung liest `claude auth status` (Feld loginExpiresAt, ohne Claude zu fragen). Ein paar
Tage vorher warnt die App. Von der Ausgabe wird nur dieses Feld und "loggedIn" gelesen, sonst nichts.
"""

import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone

from backend import protokoll

WARNEN_TAGE = 3                  # so viele Tage vor dem Ablauf warnt die App
PRUEFEN_S = 6 * 3600             # so oft wird das Ablaufdatum gelesen

SATZ_LIMIT = "Mein Limit bei Claude ist erreicht. Ab {zeit} geht es wieder."
SATZ_LIMIT_OHNE_ZEIT = "Mein Limit bei Claude ist erreicht. Wann es wieder geht, steht in der App."
SATZ_ANMELDUNG = "Meine Anmeldung bei Claude ist abgelaufen. Was zu tun ist, steht in der App."
ANLEITUNG = "Im Terminal „claude auth login“ ausführen, danach Jarvis neu starten."

_LIMIT = re.compile(r"hit your (?P<welches>[\w-]+ )?limit(?:.*?resets\s+(?P<wann>[^(·\n]+?))?\s*(?:\((?P<zone>[^)]+)\))?\s*$",
                    re.IGNORECASE | re.S)
_ANMELDUNG = re.compile(r"authentication_error|oauth token has expired|please run /login|not logged in|"
                        r"invalid api key|login required|401", re.IGNORECASE)

jetzt: dict | None = None        # {"art": "limit"|"anmeldung", "text", "wann", "seit"}, None = alles gut
_gesagt: set[str] = set()        # welche Art schon einmal gesagt wurde (bis es wieder klappt)
bald_ablauf: dict | None = None  # {"datum", "tage", "text"} wenn die Anmeldung bald ablaeuft
_bei_wechsel = None


def bei_wechsel(aufruf) -> None:
    """aufruf(daten) bekommt jeden Wechsel (fuer die App)."""
    global _bei_wechsel
    _bei_wechsel = aufruf


def _uhrzeit(roh: str) -> str:
    """'5pm' -> '17 Uhr', '1:50am' -> '1 Uhr 50', '12am' -> 'Mitternacht', 'Dec 12, 5pm' -> '12.12., 17 Uhr'."""
    roh = roh.strip().rstrip(".")
    datum = ""
    m = re.match(r"(?i)(?P<mon>[a-z]{3})\w*\s+(?P<tag>\d{1,2}),?\s*(?:at\s+)?(?P<rest>.*)$", roh)
    if m:
        monate = "jan feb mar apr may jun jul aug sep oct nov dec".split()
        if m["mon"].lower() in monate:
            datum = f"{int(m['tag'])}.{monate.index(m['mon'].lower()) + 1}., "
            roh = m["rest"]
    m = re.match(r"(?i)(?P<h>\d{1,2})(?::(?P<min>\d{2}))?\s*(?P<ap>am|pm)?$", roh.strip())
    if not m:
        return datum + roh
    h, minute, ap = int(m["h"]), int(m["min"] or 0), (m["ap"] or "").lower()
    if ap == "pm" and h != 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if h == 0 and minute == 0:
        return datum + "Mitternacht"
    return datum + (f"{h} Uhr {minute}" if minute else f"{h} Uhr")


def erkennen(meldung: str) -> dict | None:
    """Ist die Fehlermeldung ein volles Limit oder eine abgelaufene Anmeldung? Sonst None."""
    m = _LIMIT.search(meldung or "")
    if m:
        wann = _uhrzeit(m["wann"]) if m["wann"] else None
        welches = (m["welches"] or "").strip().lower()
        art = {"weekly": "Wochenlimit", "5-hour": "Fünf-Stunden-Limit"}.get(welches, "Limit")
        text = f"{art} bei Claude erreicht." + (f" Wieder frei ab {wann}." if wann else "")
        return {"art": "limit", "wann": wann, "text": text,
                "satz": SATZ_LIMIT.format(zeit=wann) if wann else SATZ_LIMIT_OHNE_ZEIT}
    if _ANMELDUNG.search(meldung or ""):
        return {"art": "anmeldung", "wann": None, "text": "Anmeldung bei Claude abgelaufen. " + ANLEITUNG,
                "satz": SATZ_ANMELDUNG}
    return None


def fehler(meldung: str) -> dict | None:
    """Vom Gehirn: ein Fehler kam. Ist es Limit oder Anmeldung, wird es Zustand, Protokoll und Anzeige.
    Gibt dann zurueck {..., "sagen": True beim ersten Mal}."""
    global jetzt
    erkannt = erkennen(meldung)
    if not erkannt:
        return None
    sagen = erkannt["art"] not in _gesagt
    _gesagt.add(erkannt["art"])
    neu = jetzt is None or jetzt.get("art") != erkannt["art"] or jetzt.get("wann") != erkannt["wann"]
    jetzt = {**erkannt, "seit": time.strftime("%H:%M")}
    if neu:
        protokoll.eintrag("Code", f"Claude: {erkannt['text']} (Meldung: {meldung.strip()[:200]})")
        _melden()
    return {**erkannt, "sagen": sagen}


def geklappt() -> None:
    """Eine Antwort von Claude kam: Limit und Anmeldung sind wieder in Ordnung."""
    global jetzt
    if jetzt is None and not _gesagt:
        return
    if jetzt is not None:
        protokoll.eintrag("Code", f"Claude geht wieder (vorher: {jetzt['text']})")
    jetzt = None
    _gesagt.clear()
    _melden()


def daten() -> dict:
    """Fuer die App: was das Band zeigen soll."""
    return {"art": jetzt["art"] if jetzt else None, "text": jetzt["text"] if jetzt else "",
            "wann": jetzt["wann"] if jetzt else None, "anleitung": ANLEITUNG,
            "bald": bald_ablauf}


def _melden() -> None:
    if _bei_wechsel:
        try:
            _bei_wechsel(daten())
        except Exception:
            pass


# ---------------------------------------------------------------- Ablaufdatum der Anmeldung

def ablauf_lesen() -> datetime | None:
    """loginExpiresAt aus `claude auth status` (lokal, kein Aufruf an Claude). None, wenn nicht lesbar."""
    try:
        aus = subprocess.run([shutil.which("claude") or "claude", "auth", "status", "--json"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        stand = json.loads(aus.stdout)
    except Exception:
        return None
    wert = stand.get("loginExpiresAt") if isinstance(stand, dict) else None
    if not wert:
        return None
    try:
        return datetime.fromisoformat(str(wert).replace("Z", "+00:00"))
    except ValueError:
        return None


def ablauf_pruefen(ablauf: datetime | None = None, jetzt_zeit: datetime | None = None) -> dict | None:
    """Setzt bald_ablauf, wenn die Anmeldung in WARNEN_TAGE Tagen oder weniger ablaeuft."""
    global bald_ablauf
    ablauf = ablauf if ablauf is not None else ablauf_lesen()
    vorher = bald_ablauf
    if ablauf is None:
        bald_ablauf = None
    else:
        jetzt_zeit = jetzt_zeit or datetime.now(timezone.utc)
        tage = (ablauf - jetzt_zeit).total_seconds() / 86400
        lokal = ablauf.astimezone()
        datum = f"{lokal.day}.{lokal.month}. um {lokal.hour}:{lokal.minute:02d}"
        if tage <= WARNEN_TAGE:
            bald_ablauf = {"datum": datum, "tage": round(tage, 1),
                           "text": (f"Die Anmeldung bei Claude läuft am {datum} ab. " if tage > 0 else
                                    "Die Anmeldung bei Claude ist abgelaufen. ") + ANLEITUNG}
        else:
            bald_ablauf = None
        if (vorher is None) != (bald_ablauf is None):
            protokoll.eintrag("Code", f"Anmeldung bei Claude läuft am {datum} ab"
                                      + (f", in {tage:.1f} Tagen: App warnt" if bald_ablauf else ""))
    if (vorher is None) != (bald_ablauf is None):
        _melden()
    return bald_ablauf
