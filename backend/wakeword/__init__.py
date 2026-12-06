"""Wake Word: hoert im Hintergrund dauernd zu, ob "Hey Jarvis" gesagt wird."""

import importlib
from collections.abc import Callable

from backend import config


def _umsetzung():
    """Holt die Umsetzung, die in config.WAKEWORD_BACKEND steht."""
    return importlib.import_module(f"backend.wakeword.{config.WAKEWORD_BACKEND}")


def starten(bei_wort: Callable[[], None], darf: Callable[[], bool]) -> None:
    """Startet das Zuhoeren in einem eigenen Faden und kehrt sofort zurueck.

    bei_wort wird aufgerufen, sobald das Wake Word erkannt ist (aus dem Faden heraus).
    darf sagt, ob gerade zugehoert werden soll. Liefert es False (z. B. waehrend
    Jarvis schon eine Runde macht), wird nichts ausgewertet.
    """
    _umsetzung().starten(bei_wort, darf)
