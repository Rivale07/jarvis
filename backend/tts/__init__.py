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


def abspielen(ton, rate: int, beim_start=None) -> None:
    """Spielt Ton aus erzeugen() ab. Blockiert, bis er fertig ist.
    beim_start (9a, neu dazu, ohne aendert sich nichts): wird mit dem Zeitpunkt (time.time()) aufgerufen,
    an dem der Ton wirklich zu hoeren ist."""
    if beim_start is None:
        _umsetzung().abspielen(ton, rate)
    else:
        _umsetzung().abspielen(ton, rate, beim_start)


def einstellen(tempo: float | None = None, lautstaerke: float | None = None) -> None:
    """9a, neu dazu: Tempo (1.0 normal) und Lautstaerke (bis 1.0) der Stimme, gilt ab dem naechsten Satz."""
    umsetzung = _umsetzung()
    if hasattr(umsetzung, "einstellen"):
        umsetzung.einstellen(tempo, lautstaerke)


def erzeugen_mit_woertern(satz: str):
    """9a, neu dazu: wie erzeugen, dazu die Woerter fuer die Anzeige. Gibt (Ton, Rate, Woerter, Pegel) zurueck.

    Woerter: [{"w": Originalwort, "t": Beginn in Sekunden}], immer die Woerter aus dem Originalsatz
    ("Huffman", nie die Aussprache "Haffmen"), auch wenn die Zeiten von der umgeschriebenen Fassung kommen.
    Die Zeiten sind echt (Lautzeiten von Piper). Piper spricht aber manchmal mehr Woerter, als dastehen
    ("1952" sind vier): Darum wird jedes Originalwort einzeln gezaehlt und den gesprochenen zugeordnet.
    Geht die Rechnung nicht auf, wird verhaeltnismaessig verteilt (zeiten_art "verteilt").
    Pegel: Lautstaerke der Stimme, 20 Werte pro Sekunde, 0 bis 100."""
    from backend.tts import aussprache
    gesprochen = aussprache.anwenden(ohne_links(satz))
    umsetzung = _umsetzung()
    woerter = _MD_LINK.sub(r"\1", satz).split()     # "[SRF](https://...)" steht als "SRF" da
    if hasattr(umsetzung, "erzeugen_mit_zeiten"):
        ton, rate, starts = umsetzung.erzeugen_mit_zeiten(gesprochen)
    else:
        (ton, rate), starts = umsetzung.erzeugen(gesprochen), None
    dauer = len(ton) / rate if rate else 0.0
    zeiten, art = _zuordnen(woerter, starts, dauer, umsetzung)
    return ton, rate, {"woerter": [{"w": w, "t": round(t, 3)} for w, t in zip(woerter, zeiten)],
                       "dauer": round(dauer, 3), "zeiten_art": art, "pegel": _pegel(ton, rate)}


def _zuordnen(woerter: list[str], starts: list[float] | None, dauer: float, umsetzung) -> tuple[list[float], str]:
    """Beginn jedes Originalworts. starts: Beginn jedes gesprochenen Worts (echt, von der Stimme)."""
    if not woerter:
        return [], "leer"
    if starts and hasattr(umsetzung, "woerter_zaehlen"):
        from backend.tts import aussprache
        anzahl = [umsetzung.woerter_zaehlen(aussprache.anwenden(ohne_links(w))) for w in woerter]
        if sum(anzahl) == len(starts):
            zeiten, i = [], 0
            for n in anzahl:
                # Ein Wort ohne Ton (z. B. eine Adresse) erscheint mit dem naechsten gesprochenen
                zeiten.append(starts[min(i, len(starts) - 1)] if n else (zeiten[-1] if zeiten else starts[0]))
                i += n
            return zeiten, "echt"
        # Rechnung geht nicht auf: nach der Zahl der gesprochenen Woerter verteilt, aber auf echten Beginn
        gesamt = max(1, sum(anzahl))
        zeiten, kum = [], 0
        for n in anzahl:
            zeiten.append(starts[min(len(starts) - 1, round(kum * len(starts) / gesamt))])
            kum += n
        return zeiten, "echt_verteilt"
    # Keine Zeiten von der Stimme: nach der Laenge der Woerter geschaetzt
    laengen = [len(w) + 2 for w in woerter]
    zeiten, kum = [], 0
    for n in laengen:
        zeiten.append(dauer * kum / sum(laengen))
        kum += n
    return zeiten, "geschaetzt"


def _pegel(ton, rate: int) -> list[int]:
    import numpy as np
    if not len(ton) or not rate:
        return []
    schritt = max(1, rate // 20)
    werte = np.asarray(ton, dtype=np.float32) / 32768.0
    n = len(werte) // schritt
    if n == 0:
        return []
    rms = np.sqrt(np.mean(werte[:n * schritt].reshape(n, schritt) ** 2, axis=1))
    spitze = float(rms.max()) or 1.0
    return [int(round(100 * v / spitze)) for v in rms]


def sprechen(satz: str) -> None:
    """Spricht einen Satz aus. Blockiert, bis er fertig ist."""
    abspielen(*erzeugen(satz))


def stoppen() -> None:
    """Bricht die laufende Ausgabe sofort ab (Unterbrechen)."""
    _umsetzung().stoppen()
