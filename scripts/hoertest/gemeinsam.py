"""Gemeinsamer Teil fuer den Hoertest (Schritt 7). Jede Stimme hat ein eigenes Skript und
eine eigene Umgebung unter data/hoertest/<name>/.venv, damit Jarvis selbst unberuehrt bleibt.

Jede Stimme erzeugt dieselben Hoerproben nach data/hoerproben/<name>/ und misst:
  - Zeit fuer das erste Stueck einer Antwort (bis zum ersten Komma, so schneidet Jarvis)
  - Zeit fuer einen normalen ganzen Satz
  - Grafikspeicher (zusaetzlich belegt laut nvidia-smi, und laut torch falls vorhanden)
Gemessen warm (nach dem Aufwaermen), Median aus 3 Laeufen.
"""

import json
import re
import statistics
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

PROJEKT = Path(__file__).resolve().parents[2]
ZIEL = PROJEKT / "data" / "hoerproben"
sys.path.insert(0, str(PROJEKT))

# Hoerproben: (Dateiname, Text). Mit "_wb" am Ende: Aussprache Woerterbuch angewendet.
NORMAL = [
    ("01_normal", "Guten Morgen. Heute ist Dienstag, und draussen sind es zwölf Grad."),
    ("02_normal", "Ich habe dir den Termin am Donnerstag um halb drei eingetragen."),
    ("03_normal", "Das klingt nach einer guten Idee. Lass uns das morgen in Ruhe angehen."),
]
ENGLISCH = [
    ("04_englisch", "Die Huffman-Codierung kannst du ganz einfach in Python oder JavaScript ausprobieren."),
    ("05_englisch", "Lade das Update vom Server und schau auf GitHub nach, ob der Fix für den Router schon drin ist."),
    ("06_englisch", "Claude Code speichert nichts in der Cloud, und das YouTube-Video dazu ist nur fünf Minuten lang."),
]
LANG = ("07_erklaerung",
        "TCP sorgt dafür, dass Daten vollständig und in der richtigen Reihenfolge ankommen. "
        "Zuerst bauen die beiden Rechner eine Verbindung auf, mit einem kurzen Handschlag aus drei Nachrichten. "
        "Danach bekommt jedes Paket eine Nummer, und der Empfänger bestätigt, was angekommen ist. "
        "Fehlt etwas, schickt der Sender es einfach noch einmal. "
        "So merkst du als Nutzer nichts davon, wenn unterwegs mal ein Paket verloren geht.")
ERSTES_STUECK = "TCP sorgt dafür,"
GANZER_SATZ = "Ich habe dir den Termin am Donnerstag um halb drei eingetragen."


def woerterbuch(text: str) -> str:
    from backend.tts import aussprache
    return aussprache.anwenden(text)


def proben() -> list[tuple[str, str]]:
    """Alle Hoerproben, englische Saetze einmal ohne und einmal mit Woerterbuch."""
    liste = list(NORMAL)
    for name, text in ENGLISCH:
        liste.append((name, text))
        liste.append((name + "_wb", woerterbuch(text)))
    liste.append(LANG)
    return liste


def speichern(datei: Path, ton: np.ndarray, rate: int) -> None:
    ton = np.asarray(ton).squeeze()
    if ton.dtype != np.int16:
        ton = (np.clip(ton.astype(np.float32), -1, 1) * 32767).astype(np.int16)
    datei.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(datei), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(ton.tobytes())


def grafik_belegt() -> int | None:
    """Belegter Grafikspeicher in MB (ganze Karte), laut nvidia-smi."""
    try:
        aus = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5)
        return int(aus.stdout.split()[0])
    except Exception:
        return None


def zeit(erzeugen, text: str, n: int = 3) -> float:
    werte = []
    for _ in range(n):
        t = time.perf_counter()
        erzeugen(text)
        werte.append(time.perf_counter() - t)
    return round(statistics.median(werte), 3)


def laufen(name: str, beschreibung: str, laden, erzeugen, extra: dict | None = None, nachher=None) -> None:
    """laden() laedt das Modell. erzeugen(text) -> (ton, rate). Schreibt Proben und Messung.
    nachher(): optional, weitere Messungen (z. B. erstes Tonstueck im Fluss), gibt ein dict zurueck."""
    ordner = ZIEL / name
    vorher = grafik_belegt()
    t = time.perf_counter()
    laden()
    ladezeit = round(time.perf_counter() - t, 1)
    for _ in range(2):                           # aufwaermen
        erzeugen("Hallo, das ist ein kurzer Test.")
    messung = {
        "stimme": name,
        "beschreibung": beschreibung,
        "ladezeit_s": ladezeit,
        "erstes_stueck_s": zeit(erzeugen, ERSTES_STUECK),
        "ganzer_satz_s": zeit(erzeugen, GANZER_SATZ),
    }
    if nachher is not None:
        messung.update(nachher())
    for datei, text in proben():
        if datei == LANG[0]:
            # Wie Jarvis: Satz fuer Satz erzeugen und mit kurzer Pause aneinanderhaengen
            teile, rate = [], 22050
            for satz in re.split(r"(?<=[.!?])\s+", text):
                ton, rate = erzeugen(satz)
                ton = np.asarray(ton).squeeze()
                if ton.dtype == np.int16:
                    ton = ton.astype(np.float32) / 32768
                teile += [ton.astype(np.float32), np.zeros(int(0.15 * rate), dtype=np.float32)]
            ton = np.concatenate(teile)
        else:
            ton, rate = erzeugen(text)
        speichern(ordner / f"{datei}.wav", ton, rate)
    nachher = grafik_belegt()
    messung["grafikspeicher_mb"] = (nachher - vorher) if vorher is not None and nachher is not None else None
    try:
        import torch
        if torch.cuda.is_available():
            messung["grafikspeicher_torch_spitze_mb"] = round(torch.cuda.max_memory_allocated() / 2**20)
    except ImportError:
        pass
    messung.update(extra or {})
    (ordner / "messung.json").write_text(json.dumps(messung, ensure_ascii=False, indent=2), encoding="utf-8")
    (ordner / "texte.txt").write_text("\n".join(f"{d}: {t}" for d, t in proben()), encoding="utf-8")
    print(json.dumps(messung, ensure_ascii=False, indent=2))
