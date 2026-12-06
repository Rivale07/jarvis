"""Hoerprobe: Qwen3-TTS 0.6B (Apache 2.0) ueber faster-qwen3-tts (CUDA Graphen), Grafikkarte.
Mit dem offiziellen Paket qwen-tts dauerte das erste Stueck 7,3 s, darum dieses Paket.
  data\\hoertest\\qwen3\\.venv\\Scripts\\python.exe scripts\\hoertest\\qwen3.py fertig    feste Stimme "Ryan"
  data\\hoertest\\qwen3\\.venv\\Scripts\\python.exe scripts\\hoertest\\qwen3.py klon      macht Thorsten nach
"""
import os
import statistics
import sys
import time

os.environ.setdefault("HF_HOME", r"D:\jarvis\data\models\hf")
import numpy as np

import gemeinsam

ART = sys.argv[1] if len(sys.argv) > 1 else "fertig"
VORLAGE = gemeinsam.ZIEL / "0_thorsten_piper" / "07_erklaerung.wav"
m = None


def laden():
    global m
    from faster_qwen3_tts import FasterQwen3TTS
    name = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice" if ART == "fertig" else "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
    m = FasterQwen3TTS.from_pretrained(name)


def _fluss(text):
    if ART == "fertig":
        return m.generate_custom_voice_streaming(text=text, speaker="Ryan", language="German")
    return m.generate_voice_clone_streaming(text=text, language="German", ref_audio=str(VORLAGE),
                                            ref_text=gemeinsam.LANG[1])


def erzeugen(text):
    teile, sr = [], 24000
    for ton, sr, _ in _fluss(text):
        teile.append(np.asarray(ton).squeeze())
    return np.concatenate(teile), sr


def erstes_tonstueck(text, n=3):
    werte = []
    for _ in range(n):
        t = time.perf_counter()
        for _ton in _fluss(text):
            werte.append(time.perf_counter() - t)
            break
    return round(statistics.median(werte), 3)


def nachher():
    return {"im_fluss_erstes_tonstueck_s": erstes_tonstueck(gemeinsam.GANZER_SATZ)}


if __name__ == "__main__":
    titel = ("2_qwen3_fertig_ryan", "Qwen3-TTS 0.6B CustomVoice, feste Stimme Ryan (keine deutsche Stimme dabei), "
             "Grafikkarte, Apache 2.0") if ART == "fertig" else \
            ("2_qwen3_klon_thorsten", "Qwen3-TTS 0.6B Base, macht die Stimme aus einer Hörprobe nach (hier Thorsten, "
             "15 s), Grafikkarte, Apache 2.0")
    gemeinsam.laufen(*titel, laden, erzeugen, nachher=nachher)
