"""Erkennung mit faster-whisper auf der Grafikkarte."""

import glob
import os
import site
import subprocess
import threading

import numpy as np

from backend import config

_modell = None


def _cuda_freigeben() -> None:
    """Die Grafikkarten Bibliotheken liegen im venv, Windows muss sie finden."""
    for basis in site.getsitepackages():
        for ordner in glob.glob(os.path.join(basis, "nvidia", "*", "bin")):
            os.add_dll_directory(ordner)
            os.environ["PATH"] = ordner + os.pathsep + os.environ["PATH"]


def laden() -> None:
    """Laedt das Modell einmal. Danach geht jede Erkennung schnell."""
    global _modell
    if _modell is not None:
        return
    if config.STT_GERAET == "cuda":
        _cuda_freigeben()
    from faster_whisper import WhisperModel
    _modell = WhisperModel(config.STT_MODELL, device=config.STT_GERAET,
                           compute_type=config.STT_RECHENART,
                           download_root=str(config.MODELL_ORDNER))
    # Erster Durchlauf ist immer langsam, darum einmal mit Stille aufwaermen
    erkennen(np.zeros(config.SAMPLERATE, dtype=np.int16).tobytes())


def _grafikkarte_last() -> int | None:
    """Wie beschaeftigt die Grafikkarte gerade ist, in Prozent. None, wenn unbekannt."""
    try:
        aus = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(aus.stdout.split()[0])
    except Exception:
        return None


def wach_halten(stopp: threading.Event) -> None:
    """Haelt die Grafikkarte wach, bis stopp gesetzt ist.

    Gibt ihr einmal pro Sekunde einen Auftrag in voller Groesse. Ist sie
    schon beschaeftigt (z. B. durch ein Spiel), ist sie ohnehin wach,
    dann passiert nichts.
    """
    if config.STT_GERAET != "cuda" or _modell is None:
        return
    last = _grafikkarte_last()
    if last is not None and last >= config.STT_WACH_NUR_UNTER_LAST:
        return
    import ctranslate2
    leer = ctranslate2.StorageView.from_array(np.zeros((1, 128, 3000), dtype=np.float32))
    while not stopp.is_set():
        _modell.model.encode(leer, to_cpu=True)
        stopp.wait(config.STT_WACH_ABSTAND_S)


letzte_werte: dict = {}     # Werte der letzten Erkennung, fuers Ablaufprotokoll


def _transkribieren(audio: bytes, **weiteres):
    """Gemeinsamer Weg fuer alle Erkennungen. Mit dem Sprachfilter von faster-whisper (vad_filter):
    Abschnitte ohne Sprache werden weggeschnitten, bevor Whisper etwas erfinden kann.
    Probe 2026-12-06: Whispers eigene Werte taugen dafuer nicht (no_speech_prob bei diesem Modell immer
    0, erfundenes "Vielen Dank." auf Stille mit avg_logprob -0,29, echtes "Stopp, stopp" -0,70). Mit dem
    Filter gaben Stille, Rauschen, Klicks, Brummen und Atmen keinen Text mehr, alle 50 echten Saetze
    (auch leise und ganz kurze) blieben gleich. Zusaetzlich: Segmente mit compression_ratio ueber
    STT_WIEDERHOLUNG_MAX (Whisper wiederholt sich, typisch fuer Erfundenes) fallen weg."""
    global letzte_werte
    laden()
    signal = np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768
    teile, _ = _modell.transcribe(signal, language=config.STT_SPRACHE, beam_size=config.STT_BEAM,
                                  condition_on_previous_text=False, vad_filter=config.STT_SPRACHFILTER,
                                  **weiteres)
    teile = list(teile)
    gut = [t for t in teile if t.compression_ratio <= config.STT_WIEDERHOLUNG_MAX]
    letzte_werte = {
        "segmente": len(teile), "verworfen": len(teile) - len(gut),
        "logprob": round(min((t.avg_logprob for t in teile), default=0.0), 2),
        "kompression": round(max((t.compression_ratio for t in teile), default=0.0), 2),
        "verworfen_text": " ".join(t.text.strip() for t in teile if t not in gut),
    }
    return gut


def erkennen_probe(audio: bytes) -> tuple[str, float]:
    """Erkennt und sagt dazu, wie sicher das letzte Wort ist (0 bis 1).

    Fuer das schlauere Satzende: Bei abgebrochenen Saetzen erfindet Whisper oft ein
    passendes letztes Wort ("Hauptstadt von" wird "Hauptstadt vorn?"), ist dabei aber
    unsicher (Probe 2026-11-30: 0,63 bis 0,73 gegen 0,96 bis 1,0 bei ganzen Saetzen).
    """
    from backend import stt
    teile = _transkribieren(audio, word_timestamps=True, initial_prompt=config.STT_HINWEIS or None,
                            hotwords=stt.wortschatz(audio))
    woerter = [w for t in teile for w in (t.words or [])]
    text = " ".join(t.text.strip() for t in teile).strip()
    return text, (woerter[-1].probability if woerter else 0.0)


def erkennen(audio: bytes, hinweis: str | None = None) -> str:
    """hinweis: fuer kurze Aeusserungen (Stoppwoerter). Ohne hinweis gilt der Wortschatz
    (Namen, Befehlswoerter, als hotwords), aber nur bei laengeren Aufnahmen."""
    from backend import stt
    teile = _transkribieren(audio, initial_prompt=hinweis or config.STT_HINWEIS or None,
                            hotwords=None if hinweis else stt.wortschatz(audio))
    return " ".join(t.text.strip() for t in teile).strip()
