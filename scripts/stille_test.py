"""Test: Merkt Jarvis, wann fertig geredet wurde?

Drei Durchgaenge. Jeweils reden und dann einfach aufhoeren.
Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.stille_test
"""

import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

from backend import audio, config

DURCHGAENGE = 3


def main() -> None:
    print("Lade Modell ...")
    audio._vad_modell()
    for nr in range(1, DURCHGAENGE + 1):
        input(f"\nDurchgang {nr}: Enter druecken, dann reden und einfach aufhoeren ...")
        print("Hoere zu ...")
        pcm = audio.aufnehmen_bis_stille()
        ende = time.strftime("%H:%M:%S")
        if not pcm:
            print(f"Nichts gehoert, nach {config.WARTEN_AUF_SPRACHE_S} Sekunden abgebrochen.")
            continue
        sekunden = len(pcm) / 2 / config.SAMPLERATE
        print(f"Aufnahme beendet ({ende}). Laenge: {sekunden:.1f} Sekunden")

        datei = Path(f"data/audio/stille_test_{nr}.wav")
        datei.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(datei), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(config.SAMPLERATE)
            f.writeframes(pcm)

        print("Spiele ab ...")
        sd.play(np.frombuffer(pcm, dtype=np.int16), config.SAMPLERATE)
        sd.wait()
    print("\nFertig.")


if __name__ == "__main__":
    main()
