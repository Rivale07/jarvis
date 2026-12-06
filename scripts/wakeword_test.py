"""Wake Word Test mit openWakeWord ("Hey Jarvis").

Hoert eine feste Zeit lang zu und zaehlt, wie oft das Wake Word anspringt.
Zwei Durchgaenge:
  treffer:  "Hey Jarvis" 20 Mal sagen, mit ein paar Sekunden Pause dazwischen
  fehler:   ein paar Minuten normal reden, auch im Discord, KEIN "Hey Jarvis"

Start aus dem Projektordner:
  .\\.venv\\Scripts\\python.exe -m scripts.wakeword_test treffer 2
  .\\.venv\\Scripts\\python.exe -m scripts.wakeword_test fehler 5
(Zahl = Minuten)

Die ganze Aufnahme wird gespeichert. So koennen wir spaeter andere
Schwellen ausprobieren, ohne neu aufzunehmen.
"""

import queue
import sys
import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

from backend import audio, config

ORDNER = Path("data/models/openwakeword")
SCHWELLEN = (0.3, 0.5, 0.7, 0.9)
STUECK = 1280            # openWakeWord will 80 ms Stuecke bei 16 kHz
SPERRE_S = 2.0           # nach einem Ausloeser so lange nichts neu zaehlen


def modell_laden():
    from openwakeword.model import Model
    return Model(wakeword_models=[str(ORDNER / "hey_jarvis_v0.1.onnx")], inference_framework="onnx",
                 melspec_model_path=str(ORDNER / "melspectrogram.onnx"),
                 embedding_model_path=str(ORDNER / "embedding_model.onnx"))


def ereignisse(werte: list[float], schwelle: float) -> list[tuple[float, float]]:
    """Macht aus den Werten pro Stueck die einzelnen Ausloeser: (Sekunde, hoechster Wert)."""
    liste, gesperrt_bis = [], -1.0
    for i, w in enumerate(werte):
        sekunde = i * STUECK / config.SAMPLERATE
        if w >= schwelle and sekunde >= gesperrt_bis:
            liste.append((sekunde, w))
            gesperrt_bis = sekunde + SPERRE_S
        elif liste and sekunde < gesperrt_bis:
            liste[-1] = (liste[-1][0], max(liste[-1][1], w))
    return liste


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    art = sys.argv[1] if len(sys.argv) > 1 else "treffer"
    minuten = float(sys.argv[2]) if len(sys.argv) > 2 else 2
    modell = modell_laden()

    if art == "treffer":
        print('Sag 20 Mal "Hey Jarvis", mit ein paar Sekunden Pause dazwischen.')
    else:
        print('Rede jetzt ganz normal, auch im Discord. Sag NICHT "Hey Jarvis".')
    print(f"Laeuft {minuten:g} Minuten. Abbrechen mit Strg+C.\n")

    geraet = sd.query_devices(config.MIKRO_GERAET, kind="input")
    rate = int(geraet["default_samplerate"])
    bloecke: queue.Queue = queue.Queue()
    alles, werte = [], []
    puffer = np.zeros(0, dtype=np.int16)
    zaehler, gesperrt_bis = 0, -1.0
    ende = time.perf_counter() + minuten * 60

    def rein(daten, frames, zeit, status):
        bloecke.put(daten[:, 0].copy())

    try:
        with sd.InputStream(samplerate=rate, channels=1, dtype="float32", blocksize=rate // 10,
                            device=config.MIKRO_GERAET, callback=rein):
            while time.perf_counter() < ende:
                block = audio._umrechnen(bloecke.get(), rate, config.SAMPLERATE)
                pcm = (np.clip(block, -1, 1) * 32767).astype(np.int16)
                alles.append(pcm)
                puffer = np.concatenate([puffer, pcm])
                while len(puffer) >= STUECK:
                    stueck, puffer = puffer[:STUECK], puffer[STUECK:]
                    wert = float(modell.predict(stueck)["hey_jarvis_v0.1"])
                    werte.append(wert)
                    sekunde = len(werte) * STUECK / config.SAMPLERATE
                    if wert >= 0.5 and sekunde >= gesperrt_bis:
                        zaehler += 1
                        gesperrt_bis = sekunde + SPERRE_S
                        print(f"  {zaehler:3d}. angesprungen bei {sekunde:6.1f} s  (Wert {wert:.2f})")
    except KeyboardInterrupt:
        print("Abgebrochen, werte bis hierhin aus.")

    stamp = time.strftime("%Y%m%d_%H%M%S")
    wav = Path(f"data/audio/wakeword_{art}_{stamp}.wav")
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(config.SAMPLERATE)
        f.writeframes(np.concatenate(alles).tobytes() if alles else b"")

    dauer = len(werte) * STUECK / config.SAMPLERATE
    zeilen = [f"Wake Word Test: {art}, {dauer / 60:.1f} Minuten, Aufnahme {wav}", ""]
    for s in SCHWELLEN:
        liste = ereignisse(werte, s)
        zeilen.append(f"Schwelle {s}: {len(liste)} Mal angesprungen  "
                      + " ".join(f"{sek:.0f}s({w:.2f})" for sek, w in liste))
    ergebnis = "\n".join(zeilen)
    Path(f"data/logs/wakeword_{art}_{stamp}.txt").write_text(ergebnis, encoding="utf-8")
    print("\n" + "=" * 50 + "\n" + ergebnis)


if __name__ == "__main__":
    main()
