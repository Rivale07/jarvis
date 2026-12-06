"""Vergleich: Whisper mit Beam 5 gegen Beam 1, mit den Aufnahmen vom 20 Saetze Test.

Jede Aufnahme wird pro Einstellung dreimal erkannt, gezaehlt wird die schnellste Zeit.
Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.beam_vergleich
"""

import sys
import time
import wave
from pathlib import Path

import numpy as np

from backend import config
from backend.stt import faster_whisper as fw
from scripts.erkennung_test import SAETZE, vereinfachen

ORDNER = Path("data/audio/erkennung_20261116_220437")
DURCHLAEUFE = 3


def main() -> None:
    fw.laden()
    aufnahmen = []
    for nr in range(1, 21):
        with wave.open(str(ORDNER / f"satz_{nr:02d}.wav"), "rb") as f:
            pcm = f.readframes(f.getnframes())
        aufnahmen.append(np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768)

    zeilen = [f"Vergleich Beam 5 gegen Beam 1, Aufnahmen aus {ORDNER}", ""]
    for beam in (5, 1):
        zeiten, texte = [], []
        for signal in aufnahmen:
            beste = None
            for _ in range(DURCHLAEUFE):
                t = time.perf_counter()
                teile, _ = fw._modell.transcribe(signal, language=config.STT_SPRACHE,
                                                 beam_size=beam, condition_on_previous_text=False)
                text = " ".join(s.text.strip() for s in teile).strip()
                dauer = time.perf_counter() - t
                beste = dauer if beste is None else min(beste, dauer)
            zeiten.append(beste)
            texte.append(text)
        gleich = sum(vereinfachen(t) == vereinfachen(s) for t, s in zip(texte, SAETZE))
        zeilen += [f"=== Beam {beam} ===",
                   f"Wortgleich: {gleich} von 20",
                   f"Dauer im Schnitt {sum(zeiten) / 20:.3f} s, am laengsten {max(zeiten):.3f} s"]
        for nr, (t, s) in enumerate(zip(texte, SAETZE), 1):
            if vereinfachen(t) != vereinfachen(s):
                zeilen.append(f"  {nr:2d}. gesagt:   {s}\n      erkannt:  {t}")
        zeilen.append("")

    ergebnis = "\n".join(zeilen)
    datei = Path(f"data/logs/beam_vergleich_{time.strftime('%Y%m%d_%H%M%S')}.txt")
    datei.write_text(ergebnis, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(ergebnis)


if __name__ == "__main__":
    main()
