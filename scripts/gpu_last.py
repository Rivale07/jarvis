"""Eigene kleine Last auf der Grafikkarte, als waere es ein Spiel (9b, fuer die Spiel Erkennung im Ablauftest).

Laedt das Whisper Modell und rechnet so lange wie angegeben ununterbrochen. Gestartet ueber "cmd /c start",
damit dieser Prozess nicht als Kind von Jarvis gilt, also fuer die Spiel Erkennung ein fremdes Programm ist.

  .\\.venv\\Scripts\\python.exe -m scripts.gpu_last 8
"""

import sys
import time

import numpy as np

from backend import config


def main() -> None:
    sekunden = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    t0 = time.monotonic()
    print(f"start, Modell laden", flush=True)
    from backend.stt import faster_whisper
    faster_whisper._cuda_freigeben()
    from faster_whisper import WhisperModel
    import ctranslate2
    modell = WhisperModel(config.STT_MODELL, device="cuda", compute_type=config.STT_RECHENART,
                          download_root=str(config.MODELL_ORDNER))
    leer = ctranslate2.StorageView.from_array(np.zeros((1, 128, 3000), dtype=np.float32))
    print(f"Modell geladen nach {time.monotonic() - t0:.1f} s", flush=True)
    ende, n = time.monotonic() + sekunden, 0
    while time.monotonic() < ende:
        modell.model.encode(leer, to_cpu=True)
        n += 1
    print(f"fertig nach {time.monotonic() - t0:.1f} s, {n} Durchgaenge", flush=True)


if __name__ == "__main__":
    main()
