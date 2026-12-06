"""Wake Word mit openWakeWord und dem fertigen Modell "Hey Jarvis", auf dem Prozessor."""

import threading
import time

import numpy as np

from backend import audio, config

_STUECK = 1280        # openWakeWord will 80 ms Stuecke bei 16 kHz
_SPERRE_S = 2.0       # nach einem Treffer so lange nichts neu ausloesen


def _laden():
    from openwakeword.model import Model
    ordner = config.WAKEWORD_ORDNER
    return Model(wakeword_models=[str(ordner / config.WAKEWORD_MODELL)], inference_framework="onnx",
                 melspec_model_path=str(ordner / "melspectrogram.onnx"),
                 embedding_model_path=str(ordner / "embedding_model.onnx"))


def starten(bei_wort, darf) -> None:
    modell = _laden()     # gleich hier laden, damit Fehler beim Start auffallen
    threading.Thread(target=_dauernd, args=(modell, bei_wort, darf), daemon=True).start()


def _dauernd(modell, bei_wort, darf) -> None:
    """Hoert immer weiter. Faellt das Mikro aus, nach kurzer Pause neu versuchen.
    Ins Log nur, wenn sich der Fehler aendert, nicht alle paar Sekunden dasselbe."""
    stand = {"fehler": None}

    def gestartet():
        if stand["fehler"]:
            print("Wake Word: Mikro wieder da")
            stand["fehler"] = None

    while True:
        try:
            _hoeren(modell, bei_wort, darf, gestartet)
        except Exception as fehler:
            if str(fehler) != stand["fehler"]:
                print(f"Wake Word: Mikro Fehler ({fehler}), versuche es laufend neu")
            stand["fehler"] = str(fehler)
            # Kurz, damit "Hey Jarvis" nach dem Wiedereinstecken gleich wieder geht (vorher 3 s)
            time.sleep(config.MIKRO_NEU_VERSUCH_S)


def _hoeren(modell, bei_wort, darf, bei_start) -> None:
    bloecke = audio.abonnieren()
    rate = audio.rate()
    bei_start()
    puffer = np.zeros(0, dtype=np.int16)
    aktiv = True
    gesperrt_bis = 0.0
    try:
        while True:
            block = audio.block_holen(bloecke)
            if not darf():
                # Jarvis ist beschaeftigt: nichts auswerten, spart Rechenzeit
                aktiv = False
                puffer = np.zeros(0, dtype=np.int16)
                continue
            if not aktiv:
                modell.reset()    # alte Werte von vor der Runde vergessen
                aktiv = True
            neu = audio._umrechnen(block, rate, config.SAMPLERATE)
            puffer = np.concatenate([puffer, (np.clip(neu, -1, 1) * 32767).astype(np.int16)])
            while len(puffer) >= _STUECK:
                stueck, puffer = puffer[:_STUECK], puffer[_STUECK:]
                wert = max(modell.predict(stueck).values())
                if wert >= config.WAKEWORD_SCHWELLE and time.perf_counter() >= gesperrt_bis:
                    gesperrt_bis = time.perf_counter() + _SPERRE_S
                    modell.reset()
                    puffer = np.zeros(0, dtype=np.int16)
                    bei_wort()
                    break
    finally:
        audio.abbestellen(bloecke)
