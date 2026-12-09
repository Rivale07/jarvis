"""Zentraler Ablauf (6k): ein einziger Zustand fuer ganz Jarvis, mit festen Uebergaengen.

Alle Teile fragen hier, was Jarvis gerade tut (jetzt(), hoert_gerade()), statt eigene Schalter zu
pflegen. Ein Wechsel geschieht sofort und unter einer Sperre, auch aus einem anderen Faden (die
Antwort liest Claude und die Stimme in eigenen Faeden). Jeder Wechsel kommt ins Ablaufprotokoll
("Zustand: spricht -> hoert, Grund: Oliver redet"), ins Tray und ans Fenster (spaeter die App).

Zustaende und Uebergaenge: siehe ERLAUBT unten und docs/aufbau.md.
Ein Uebergang, der nicht in ERLAUBT steht, wird ausgefuehrt, aber als UNERLAUBT protokolliert:
So aendert sich das Verhalten nicht, und der Ablauftest zeigt jede Luecke in der Liste.
"""

import threading

from backend import protokoll

# Text fuer Statuszeile und Tray
TEXTE = {
    "wartet": "Bereit.",
    "hoert": "Hoere zu ...",
    "folgefrage": "Hoere noch zu ...",
    "erkennt": "Erkenne ...",
    "denkt": "Denke ...",
    "sucht": "Sucht im Netz ...",
    "spricht": "Spricht ...",
    "unterbrochen": "Unterbrochen.",
    "pausiert": "Pausiert.",
    "kein_mikro": "Kein Mikro gefunden. Ich versuche es weiter.",
}

# Erlaubte Uebergaenge. Derselbe Zustand mit neuem Text (z. B. "denkt" -> "Denkt gruendlich") ist immer erlaubt.
# pausiert und kein_mikro koennen jederzeit kommen (Tray, Headset ab).
_IMMER = {"pausiert", "kein_mikro"}
ERLAUBT = {
    "wartet":       {"hoert", "denkt"},                          # Ausloeser oder getippte Frage
    "hoert":        {"erkennt", "wartet"},                       # Oliver hat geredet, oder nichts gehoert
    "folgefrage":   {"erkennt", "wartet"},
    "erkennt":      {"hoert", "denkt", "wartet"},                # nur "Jarvis": weiter zuhoeren; Stoppwort, nichts
    "denkt":        {"sucht", "spricht", "hoert", "unterbrochen", "folgefrage", "wartet"},
    "sucht":        {"denkt", "spricht", "hoert", "unterbrochen", "folgefrage", "wartet"},
    "spricht":      {"sucht", "hoert", "unterbrochen", "folgefrage", "wartet"},
    "unterbrochen": {"hoert", "wartet"},
    "pausiert":     {"wartet", "hoert", "denkt", "erkennt", "folgefrage"},
    "kein_mikro":   {"wartet", "hoert", "denkt"},
}
# Waehrend dieser Zustaende nimmt Jarvis auf oder erkennt: dann unterbricht ein Ausloeser nichts
_HOEREN = {"hoert", "folgefrage", "erkennt"}

_sperre = threading.Lock()
_zustand = "wartet"
_text = TEXTE["wartet"]


class Abbruch:
    """Warum eine laufende Antwort abgebrochen wurde (6k, vorher drei getrennte Schalter abbruch,
    stoppwort und durch_reden). Gruende: "ausloeser" (Wake Word, Taste, Fenster, Pause), "reden"
    (Oliver redet lang), "stoppwort" und "stopp" (9a: Esc oder Klick in der App). Mehrere koennen zusammenkommen (Wake Word, dann redet Oliver
    weiter). Der erste kommt ins Protokoll, alle zaehlen fuer wegen()."""

    def __init__(self, nr: int | None = None):
        self._sperre = threading.Lock()
        self._gruende: list[str] = []
        self._nr = nr

    def setzen(self, grund: str) -> bool:
        """Merkt den Grund. True, wenn es der erste war (die Antwort war bis jetzt nicht abgebrochen)."""
        with self._sperre:
            erster = not self._gruende
            if grund not in self._gruende:
                self._gruende.append(grund)
        if erster:
            protokoll.eintrag("Ablauf", f"Antwort abgebrochen, Grund: {grund}", self._nr)
        return erster

    def ist(self) -> bool:
        return bool(self._gruende)

    def wegen(self, grund: str) -> bool:
        return grund in self._gruende


def jetzt() -> str:
    return _zustand


def text() -> str:
    return _text


def hoert_gerade() -> bool:
    """True, solange Jarvis aufnimmt oder erkennt. Dann unterbricht ein Ausloeser nichts."""
    return _zustand in _HOEREN


def erlaubt(alt: str, neu: str) -> bool:
    return neu == alt or neu in _IMMER or neu in ERLAUBT.get(alt, set())


def wechseln(neu: str, grund: str, text: str | None = None, nur_aus: set[str] | None = None) -> str | None:
    """Wechselt den Zustand sofort. grund: kurz, fuers Protokoll ("Oliver redet", "Antwort fertig").
    text ersetzt den Standardtext der Statuszeile. Gibt den Text zurueck. Tray und Fenster
    bekommen den Wechsel von fenster.py (das Tray nur aus dem Hauptfaden).

    nur_aus: Nur wechseln, wenn Jarvis gerade in einem dieser Zustaende ist. Pruefen und Wechseln
    geschehen in einem Schritt. Damit kann ein spaetes Ereignis aus einem anderen Faden (erster Ton,
    Suche vorbei) keinen neueren Zustand mehr ueberschreiben (z. B. "hoert", weil Oliver redet).
    Dann bleibt alles, wie es ist, und es kommt None zurueck."""
    global _zustand, _text
    if neu not in TEXTE:
        raise ValueError(f"Unbekannter Zustand: {neu}")
    text = text or TEXTE[neu]
    with _sperre:
        alt, alt_text = _zustand, _text
        if nur_aus is not None and alt not in nur_aus:
            protokoll.eintrag("Ablauf", f"Zustand bleibt {alt}, {neu} kommt zu spät, Grund: {grund}")
            return None
        _zustand, _text = neu, text
    if (alt, alt_text) != (neu, text):
        zusatz = f" ({text})" if text != TEXTE[neu] else ""
        if erlaubt(alt, neu):
            protokoll.eintrag("Ablauf", f"Zustand: {alt} → {neu}{zusatz}, Grund: {grund}")
        else:
            protokoll.eintrag("Ablauf", f"UNERLAUBTER Zustand: {alt} → {neu}{zusatz}, Grund: {grund}")
            print(f"Ablauf: unerlaubter Wechsel {alt} -> {neu} ({grund})")
    return text
