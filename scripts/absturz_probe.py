"""Probe zum Absturz vom 2026-12-01: Stille abspielen und gleichzeitig stoppen, optional mit
Neuaufsetzen von PortAudio. Nicht hoerbar (nur Stille). Stuerzt ab oder sagt "ueberlebt".
  .\\.venv\\Scripts\\python.exe -X faulthandler -m scripts.absturz_probe [neu] [sekunden]
"""
import random
import sys
import threading
import time

import numpy as np

from backend import audio
from backend.tts import piper

NEU = "neu" in sys.argv
DAUER = float(next((a for a in sys.argv[1:] if a.replace(".", "").isdigit()), "20"))
ende = threading.Event()
still = np.zeros(int(0.3 * 22050), dtype=np.int16)


def wiedergabe():
    while not ende.is_set():
        piper.spielen_echt(still, 22050)


def stoppen():
    while not ende.is_set():
        time.sleep(random.random() * 0.2)
        piper.stoppen_echt()


def neu():
    while not ende.is_set():
        time.sleep(random.random() * 0.15)
        audio._portaudio_neu(True)


faeden = [threading.Thread(target=wiedergabe), threading.Thread(target=stoppen)]
if NEU:
    faeden.append(threading.Thread(target=neu))
for t in faeden:
    t.start()
time.sleep(DAUER)
ende.set()
for t in faeden:
    t.join()
print("ueberlebt", flush=True)
