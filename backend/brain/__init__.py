"""Das Gehirn. Im Moment Claude Code, spaeter austauschbar."""

import importlib
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta

from backend import config


def _umsetzung():
    """Holt die Umsetzung, die in config.BRAIN_BACKEND steht."""
    return importlib.import_module(f"backend.brain.{config.BRAIN_BACKEND}")


def vorbereiten(modell: str) -> None:
    """Startet das Gehirn vorab, damit die erste Frage nicht warten muss."""
    _umsetzung().vorbereiten(modell)


def neu_starten() -> None:
    """9a, neu dazu: Startet das Gehirn neu, damit eine geaenderte Persona wirkt. Das Gespraech
    bis hierher ist danach vergessen. Die Gehirne werden wie beim Start aufgewaermt (Opus nie)."""
    _umsetzung().neu_starten()
    for name in sorted(config.GEHIRNE, key=lambda n: n == config.GEHIRN_STANDARD):
        modell = config.GEHIRNE[name]
        if config.AUFWAERM_RUNDEN.get(modell, 1) > 0:
            vorbereiten(modell)


_WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
_MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"]


def _tag(t: datetime) -> str:
    return f"{_WOCHENTAGE[t.weekday()]}, {t.day}. {_MONATE[t.month - 1]}"


def _jetzt() -> str:
    """Datum, Wochentag und Uhrzeit als kurzer deutscher Text, dazu die naechsten Tage.

    Die naechsten Tage stehen fertig ausgerechnet dabei, weil Claude sich bei
    "uebermorgen" verrechnet hat (2026-11-17: Dienstag plus zwei ergab Freitag).
    Jeder Tag ist zusaetzlich mit "in 3 Tagen" usw. beschriftet, weil Claude
    trotz Liste beim Abzaehlen die Zeile verwechselt hat ("in drei Tagen" ergab
    Samstag statt Freitag).
    """
    t = datetime.now()
    namen = {1: "morgen, in 1 Tag", 2: "übermorgen, in 2 Tagen"}
    folgende = "; ".join(
        f"{namen.get(n, f'in {n} Tagen')}: {_tag(t + timedelta(days=n))}" for n in range(1, 8))
    return (f"{_tag(t)} {t.year}, {t:%H:%M} Uhr. Die nächsten Tage: {folgende}")


def bei_werkzeug(aufruf: Callable[[str, dict], None] | None) -> None:
    """Meldet, wenn das Gehirn ein Werkzeug benutzt: aufruf(name, eingaben), z. B.
    ("WebSearch", {"query": "..."}). Laeuft im Faden, der die Antwort liest."""
    _umsetzung().bei_werkzeug(aufruf)


def schreiben(auftrag: str) -> tuple[str, str | None] | None:
    """9b, neu dazu: Spielt die Umsetzung den Gedaechtnis-Schreiber selbst (das Testgehirn), erledigt sie den
    Auftrag hier und gibt (Ausgabe, Fehler oder None) zurueck. None heisst: das echte Claude schreibt, wie
    bisher (gedaechtnis.py startet es selbst)."""
    eigen = getattr(_umsetzung(), "schreiben", None)
    return eigen(auftrag) if eigen else None


def fragen(text: str, modell: str) -> Iterator[str]:
    """Schickt Text ans Gehirn und liefert die Antwort stueckweise zurueck.

    Jeder Frage wird die aktuelle Zeit vorangestellt, nur als Information.
    """
    mit_zeit = f"[Aktuelle Zeit: {_jetzt()}]\n{text}"
    yield from _umsetzung().fragen(mit_zeit, modell)
