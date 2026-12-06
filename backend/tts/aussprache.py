"""Aussprache Woerterbuch: ersetzt Woerter nur im Text, der zur Stimme geht.

Die Datei (config.AUSSPRACHE_DATEI) bearbeitet Oliver selbst. Eine Zeile pro Eintrag,
das Format steht oben in der Datei:
    Huffman = Haffmen          Umschreibung: so schreiben, wie es klingen soll
    Huffman = [[hˈafmən]]      Lautschrift: wird direkt als Laute an Piper gegeben
Zeilen mit # sind Kommentare. Gross und klein ist beim Suchen egal. Gesucht wird am
Wortanfang, Endungen bleiben dran ("Updates" mit "Update = Apdeit" wird "Apdeits").
Bei Lautschrift kommen uebliche Endungen mit in die Laute ("Updates" wird [[ˈapdeɪts]]).
Laengere Eintraege gehen vor ("Claude Code" vor "Claude").
Aenderungen an der Datei gelten sofort, ohne Neustart. Das Fenster zeigt immer das richtige Wort.

Lautschrift versteht nur Piper (Schreibweise [[ ... ]]). Eine andere Stimme spaeter braucht
dafuer eine eigene Loesung, die Umschreibung geht mit jeder.
"""

import re
import threading

from backend import config

# Deutsche Endungen und ihre Laute, damit "Updates" mit Lautschrift nicht zerfaellt
_ENDUNGEN = {"s": "s", "es": "əs", "n": "n", "en": "ən", "e": "ə", "er": "ɜ", "ern": "ɜn", "ers": "ɜs"}

_lock = threading.Lock()
_stand = None              # Aenderungszeit der Datei beim letzten Einlesen
_muster: re.Pattern | None = None
_ersatz: dict[str, str] = {}


def _einlesen() -> None:
    global _stand, _muster, _ersatz
    datei = config.AUSSPRACHE_DATEI
    try:
        stand = datei.stat().st_mtime
    except OSError:
        _stand, _muster, _ersatz = None, None, {}
        return
    if stand == _stand:
        return
    ersatz = {}
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        wort, _, sprich = zeile.partition("=")
        sprich = sprich.split("    #")[0].strip()      # Kommentar hinter dem Eintrag erlaubt
        if wort.strip() and sprich:
            ersatz[wort.strip().lower()] = sprich
    woerter = sorted(ersatz, key=len, reverse=True)
    _muster = re.compile(r"(?<!\w)(" + "|".join(re.escape(w) for w in woerter) + r")(\w*)",
                         re.IGNORECASE) if woerter else None
    _ersatz, _stand = ersatz, stand


def _ersetzen(treffer: re.Match) -> str:
    sprich, endung = _ersatz[treffer.group(1).lower()], treffer.group(2)
    lautschrift = re.fullmatch(r"\[\[(.*)\]\]", sprich)
    if not lautschrift:
        return sprich + endung
    laute = lautschrift.group(1).strip()
    if endung.lower() in _ENDUNGEN:
        return f"[[{laute}{_ENDUNGEN[endung.lower()]}]]"
    if endung:
        return f"[[{laute}]]{endung}"     # unbekannte Endung: als Text dahinter
    return f"[[{laute}]]"


def anwenden(satz: str) -> str:
    """Gibt den Satz so zurueck, wie ihn die Stimme sprechen soll."""
    with _lock:
        _einlesen()
        if _muster is None:
            return satz
        return _muster.sub(_ersetzen, satz)
