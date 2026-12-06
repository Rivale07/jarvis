"""Hoerprobe: XTTS-v2 (coqui-tts), macht die Stimme aus einer Hoerprobe nach, Grafikkarte.
Lizenz der Gewichte: Coqui Public Model License (CPML), nur nicht gewerblich, privat ok.
  data\\hoertest\\xtts\\.venv\\Scripts\\python.exe scripts\\hoertest\\xtts.py
"""
import os
import statistics
import time

os.environ["COQUI_TOS_AGREED"] = "1"          # Zustimmung zur CPML (privater Gebrauch)
os.environ.setdefault("TTS_HOME", r"D:\jarvis\data\models\coqui")
# coqui-tts 0.28 laedt XTTS von Hugging Face. Ohne HF_HOME landete es auf C: (Fehler 2026-11-30)
os.environ.setdefault("HF_HOME", r"D:\jarvis\data\models\hf")
import numpy as np

import gemeinsam

VORLAGE = gemeinsam.ZIEL / "0_thorsten_piper" / "07_erklaerung.wav"
modell = None
latent = None
sprecher = None


def laden():
    global modell, latent, sprecher
    import soundfile
    import torch
    import torchaudio
    import TTS.tts.models.xtts as xtts_modul
    from TTS.api import TTS

    def wav_laden(pfad, rate):
        # Ersatz fuer torchaudio.load: das braucht unter Windows FFmpeg als Systembibliothek
        ton, r = soundfile.read(str(pfad), dtype="float32")
        ton = torch.from_numpy(ton).unsqueeze(0)
        return torchaudio.functional.resample(ton, r, rate) if r != rate else ton
    xtts_modul.load_audio = wav_laden
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda")
    modell = tts.synthesizer.tts_model
    latent, sprecher = modell.get_conditioning_latents(audio_path=[str(VORLAGE)])


def erzeugen(text):
    aus = modell.inference(text, "de", latent, sprecher)
    return np.asarray(aus["wav"]), 24000


def nachher():
    werte = []
    for _ in range(3):
        t = time.perf_counter()
        for _stueck in modell.inference_stream(gemeinsam.GANZER_SATZ, "de", latent, sprecher):
            werte.append(time.perf_counter() - t)
            break
    return {"im_fluss_erstes_tonstueck_s": round(statistics.median(werte), 3)}


gemeinsam.laufen("3_xtts_klon_thorsten", "XTTS-v2, macht die Stimme aus einer Hörprobe nach (hier Thorsten, 15 s), "
                 "Grafikkarte, Lizenz CPML (nur privat)", laden, erzeugen, nachher=nachher)
