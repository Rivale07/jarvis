"""Text zu Sprache, lokal."""

import importlib
import re

from backend import config


def _umsetzung():
    """Holt die Umsetzung, die in config.TTS_BACKEND steht."""
    return importlib.import_module(f"backend.tts.{config.TTS_BACKEND}")


def laden() -> None:
    """Laedt die Stimme vorab, damit der erste Satz nicht wartet."""
    _umsetzung().laden()


def erzeugen(satz: str):
    """Macht aus einem Satz Ton, ohne ihn abzuspielen. Gibt (Ton, Abtastrate) zurueck.

    Getrennt von abspielen, damit der naechste Satz schon entsteht,
    waehrend der aktuelle noch laeuft. Vorher wird das Aussprache Woerterbuch
    angewendet (nur fuer die Stimme, gilt fuer jede Umsetzung).
    """
    from backend.tts import aussprache
    return _umsetzung().erzeugen(aussprache.anwenden(ohne_links(satz)))


_MD_LINK = re.compile(r"\[([^\]]*)\]\((?:https?://|www\.)[^)]*\)")
_ADRESSE = re.compile(r"\(?\b(?:https?://|www\.)\S+")
_PFAD = re.compile(r"\b([a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,6})/\S*", re.IGNORECASE)


def ohne_links(satz: str) -> str:
    """Webadressen werden nie vorgelesen, auch wenn Claude nach einer Suche doch eine hinschreibt.
    "[SRF](https://srf.ch/...)" wird zu "SRF", eine nackte Adresse faellt ganz weg,
    "python.org/downloads" wird zu "python.org"."""
    satz = _MD_LINK.sub(r"\1", satz)
    # 6i: Text in eckigen Klammern ist nie zum Vorlesen (Steuerzeichen, Notizen von Claude wie
    # "[Wetter-Tool nötig, ...]", Schlusslauf 2026-12-06). Formatregel, keine Bedeutung.
    satz = re.sub(r"\[[^\]]*\]", "", satz)
    satz = _ADRESSE.sub("", satz)
    satz = _PFAD.sub(r"\1", satz)
    return re.sub(r"\s+([.,:;!?])", r"\1", re.sub(r"\s{2,}", " ", satz)).strip()


def abspielen(ton, rate: int) -> None:
    """Spielt Ton aus erzeugen() ab. Blockiert, bis er fertig ist."""
    _umsetzung().abspielen(ton, rate)


def sprechen(satz: str) -> None:
    """Spricht einen Satz aus. Blockiert, bis er fertig ist."""
    abspielen(*erzeugen(satz))


def stoppen() -> None:
    """Bricht die laufende Ausgabe sofort ab (Unterbrechen)."""
    _umsetzung().stoppen()
