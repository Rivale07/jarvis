"""Hoerprobe: Pocket TTS von Kyutai (MIT Code, CC-BY-4.0 Gewichte), Prozessor.
  data\\hoertest\\pocket\\.venv\\Scripts\\python.exe scripts\\hoertest\\pocket.py fertig   deutsche Stimme "juergen"
  data\\hoertest\\pocket\\.venv\\Scripts\\python.exe scripts\\hoertest\\pocket.py klon     macht Thorsten nach
"""
import os
import statistics
import sys
import time

os.environ.setdefault("HF_HOME", r"D:\jarvis\data\models\hf")
import gemeinsam

ART = sys.argv[1] if len(sys.argv) > 1 else "fertig"
VORLAGE = gemeinsam.ZIEL / "0_thorsten_piper" / "07_erklaerung.wav"
m = None
stimme = None


def laden():
    global m, stimme
    from pocket_tts import TTSModel
    m = TTSModel.load_model(language="german")
    stimme = m.get_state_for_audio_prompt("juergen" if ART == "fertig" else str(VORLAGE), truncate=True)


def erzeugen(text):
    ton = m.generate_audio(stimme, text, max_tokens=400)
    return ton.detach().cpu().numpy(), m.sample_rate


def nachher():
    werte = []
    for _ in range(3):
        t = time.perf_counter()
        for _stueck in m.generate_audio_stream(stimme, gemeinsam.GANZER_SATZ):
            werte.append(time.perf_counter() - t)
            break
    return {"im_fluss_erstes_tonstueck_s": round(statistics.median(werte), 3)}


if ART == "fertig":
    gemeinsam.laufen("4_pocket_juergen", "Pocket TTS (Kyutai), deutsche Stimme Juergen, Prozessor, kann Stimmen "
                     "nachmachen, MIT und CC-BY-4.0", laden, erzeugen, nachher=nachher)
else:
    gemeinsam.laufen("4_pocket_klon_thorsten", "Pocket TTS (Kyutai), macht die Stimme aus einer Hörprobe nach "
                     "(hier Thorsten), Prozessor, MIT und CC-BY-4.0", laden, erzeugen, nachher=nachher)
