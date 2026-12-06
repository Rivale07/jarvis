"""Hoerprobe: Kokoro 82M, deutsche Stimme "Martin" (ONNX, Apache 2.0). Prozessor.
  data\\hoertest\\kokoro\\.venv\\Scripts\\python.exe scripts\\hoertest\\kokoro.py
"""
from pathlib import Path

import gemeinsam

MODELL = Path(gemeinsam.PROJEKT) / "data" / "hoertest" / "kokoro" / "modell"
k = None


import sys

GPU = "--gpu" in sys.argv


def laden():
    global k
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    if GPU:
        ort.preload_dlls()
        sitzung = ort.InferenceSession(str(MODELL / "kokoro-martin.onnx"), providers=["CUDAExecutionProvider"])
        k = Kokoro.from_session(sitzung, str(MODELL / "voices-martin.npz"))
    else:
        sitzung = ort.InferenceSession(str(MODELL / "kokoro-martin.onnx"), providers=["CPUExecutionProvider"])
        k = Kokoro.from_session(sitzung, str(MODELL / "voices-martin.npz"))


def erzeugen(text):
    ton, rate = k.create(text, voice="martin", lang="de", speed=1.0)
    return ton, rate


if GPU:
    gemeinsam.laufen("1_kokoro_martin_gpu", "Kokoro 82M Deutsch, Stimme Martin, ONNX auf der Grafikkarte, Apache 2.0, "
                     "kann keine Stimmen nachmachen", laden, erzeugen)
else:
    gemeinsam.laufen("1_kokoro_martin", "Kokoro 82M Deutsch, Stimme Martin, ONNX auf dem Prozessor, Apache 2.0, "
                     "kann keine Stimmen nachmachen", laden, erzeugen)
