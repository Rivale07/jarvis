"""Sprache zu Text, lokal."""

import importlib
import threading

from backend import config


def _umsetzung():
    """Holt die Umsetzung, die in config.STT_BACKEND steht."""
    return importlib.import_module(f"backend.stt.{config.STT_BACKEND}")


def laden() -> None:
    """Laedt das Modell vorab, damit die erste Erkennung nicht wartet."""
    _umsetzung().laden()


def wach_halten(stopp: threading.Event) -> None:
    """Haelt die Erkennung bereit, bis stopp gesetzt ist (blockiert so lange).

    Gedacht fuer die Zeit, in der geredet wird. Kann die Umsetzung das
    nicht oder braucht es nicht, kehrt die Funktion sofort zurueck.
    """
    if not config.STT_WACH_HALTEN:
        return
    umsetzung = _umsetzung()
    if hasattr(umsetzung, "wach_halten"):
        umsetzung.wach_halten(stopp)


_wortschatz_quelle = None


def wortschatz_quelle(quelle) -> None:
    """quelle() liefert den aktuellen Wortschatz als Text (Namen aus dem Gedaechtnis, Befehlswoerter).
    Nur Wortschatz, kein Ausloeser: Er hilft Whisper, seltene Woerter richtig zu schreiben."""
    global _wortschatz_quelle
    _wortschatz_quelle = quelle


def wortschatz(audio: bytes) -> str | None:
    """Wortschatz fuer diese Aufnahme. Nur bei laengeren Aufnahmen: Bei kurzen dichtet Whisper
    sonst Woerter hinein (Probe 2026-12-03: "Sei still" wurde "Streich")."""
    if _wortschatz_quelle is None or len(audio) < config.STT_WORTSCHATZ_AB_S * 2 * config.SAMPLERATE:
        return None
    try:
        return _wortschatz_quelle() or None
    except Exception:
        return None


def letzte_werte() -> dict:
    """Whispers Werte der letzten Erkennung (fuers Ablaufprotokoll), falls die Umsetzung sie kennt."""
    return dict(getattr(_umsetzung(), "letzte_werte", {}) or {})


def erkennen(audio: bytes) -> str:
    """Macht aus einer Aufnahme den gesprochenen Text."""
    if not audio:
        return ""
    return _umsetzung().erkennen(audio)


def erkennen_probe(audio: bytes) -> tuple[str, float]:
    """Wie erkennen, gibt aber dazu, wie sicher das letzte Wort ist (0 bis 1).
    Fuer das schlauere Satzende. Kann die Umsetzung das nicht, gilt es als sicher (1.0)."""
    if not audio:
        return "", 0.0
    umsetzung = _umsetzung()
    if hasattr(umsetzung, "erkennen_probe"):
        return umsetzung.erkennen_probe(audio)
    return umsetzung.erkennen(audio), 1.0


def erkennen_mit_hinweis(audio: bytes, hinweis: str) -> str:
    """Wie erkennen, aber mit einem Hinweis, was vermutlich gesagt wurde.

    Fuer sehr kurze Aeusserungen, z. B. Stoppwoerter. Fuer normale Fragen nicht
    verwenden: ein Hinweis kann Woerter hineindichten (Test 2026-11-16).
    """
    if not audio:
        return ""
    return _umsetzung().erkennen(audio, hinweis)
