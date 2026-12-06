"""Mikro Test: 5 Sekunden aufnehmen, Lautstaerke zeigen, Aufnahme vorspielen.

Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.mikro_test
"""

import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

from backend import audio, config

SEKUNDEN = 5
DATEI = Path("data/audio/mikro_test.wav")


def main() -> None:
    geraet = sd.query_devices(config.MIKRO_GERAET, kind="input")
    print(f"Mikro: {geraet['name']}")
    input("Enter druecken, dann 5 Sekunden lang normal reden ...")
    print("Aufnahme laeuft ...")
    pcm = audio.aufnehmen(SEKUNDEN)
    print("Fertig.")

    signal = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    spitze = float(np.abs(signal).max())
    print(f"Lautester Moment: {spitze:.0%} von voll")
    if spitze < 0.01:
        print("=> Fast nichts angekommen. Stummtaste am Headset oder Mikro Pegel in Windows pruefen.")
    elif spitze < 0.1:
        print("=> Sehr leise. Mikro naeher an den Mund oder Pegel in Windows hoeher stellen.")
    elif spitze > 0.98:
        print("=> Zu laut, es uebersteuert. Pegel in Windows etwas runter.")
    else:
        print("=> Lautstaerke passt.")

    DATEI.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(DATEI), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(config.SAMPLERATE)
        f.writeframes(pcm)
    print(f"Gespeichert: {DATEI.resolve()}")

    print("Spiele die Aufnahme jetzt ueber das Headset ab ...")
    sd.play(signal, config.SAMPLERATE)
    sd.wait()


if __name__ == "__main__":
    main()
