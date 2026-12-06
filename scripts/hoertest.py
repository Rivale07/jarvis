"""Hoertest: lokale Stimmen sprechen dieselben Saetze, du waehlst eine.

Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.hoertest
Chatterbox war am 2026-11-16 auch dabei und ist rausgeflogen (siehe Entscheidungen).
"""

import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
from piper import PiperVoice

from scripts.hoertest_saetze import SAETZE

ORDNER = Path("data/audio/hoertest")
PIPER = {
    "Thorsten (Piper, männlich)": Path("data/models/piper/de_DE-thorsten-high.onnx"),
    "Kerstin (Piper, weiblich)": Path("data/models/piper/de_DE-kerstin-low.onnx"),
}


def piper_erzeugen(name: str, modell: Path) -> list[dict]:
    """Erzeugt alle Saetze mit einer Piper Stimme und misst die Zeit."""
    stimme = PiperVoice.load(str(modell))
    list(stimme.synthesize("Hallo."))   # aufwaermen
    kurz = modell.stem
    zeiten = []
    for nr, satz in enumerate(SAETZE, 1):
        t = time.perf_counter()
        teile, erster_ton = [], None
        for stueck in stimme.synthesize(satz):
            if erster_ton is None:
                erster_ton = time.perf_counter() - t
            teile.append(stueck.audio_int16_bytes)
            rate = stueck.sample_rate
        dauer = time.perf_counter() - t
        pcm = b"".join(teile)
        with wave.open(str(ORDNER / f"{kurz}_{nr}.wav"), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(pcm)
        zeiten.append({"satz": nr, "rechnen_s": round(dauer, 2),
                       "laenge_s": round(len(pcm) / 2 / rate, 2)})
    return zeiten


def abspielen(datei: Path) -> None:
    with wave.open(str(datei)) as f:
        rate = f.getframerate()
        signal = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16)
    sd.play(signal, rate)
    sd.wait()


def main() -> None:
    ORDNER.mkdir(parents=True, exist_ok=True)
    stimmen = {}   # Name -> (Dateianfang, Zeiten)

    for name, modell in PIPER.items():
        print(f"Erzeuge {name} ...")
        stimmen[name] = (modell.stem, piper_erzeugen(name, modell))

    print("\n" + "=" * 60)
    print("Wie lange jede Stimme fuer einen Satz rechnet (weniger ist besser):")
    for name, (_, zeiten) in stimmen.items():
        rechnen = [z["rechnen_s"] for z in zeiten]
        print(f"  {name:45s} {min(rechnen):.2f} bis {max(rechnen):.2f} s")
    print("=" * 60)

    for buchstabe, (name, (anfang, _)) in zip("ABC", stimmen.items()):
        input(f"\nStimme {buchstabe}: {name}. Enter zum Anhoeren ...")
        for nr in range(1, len(SAETZE) + 1):
            abspielen(ORDNER / f"{anfang}_{nr}.wav")
            time.sleep(0.4)

    print("\nFertig. Nochmals anhoeren: Dateien liegen in", ORDNER.resolve())


if __name__ == "__main__":
    main()
