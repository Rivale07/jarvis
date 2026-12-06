"""20 Saetze Test: Wie gut erkennt Jarvis, was gesagt wird?

Ziel: mindestens 19 von 20 richtig. Richtig heisst: die Bedeutung stimmt.
Ist ein Satz nicht Wort fuer Wort gleich, fragt das Programm nach.
Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.erkennung_test
"""

import re
import time
import wave
from pathlib import Path

from backend import audio, config, stt

SAETZE = [
    "Wie wird das Wetter morgen in Bern?",
    "Erinnere mich heute Abend daran, den Müll rauszubringen.",
    "Spiel bitte etwas ruhige Musik.",
    "Wie lange brauche ich mit dem Zug nach Zürich?",
    "Schreib eine kurze Nachricht an meine Mutter.",
    "Was steht heute in meinem Kalender?",
    "Mach die Musik etwas leiser.",
    "Kannst du mir ein einfaches Rezept für Spaghetti geben?",
    "Öffne bitte den Ordner mit meinen Fotos.",
    "Wie spät ist es gerade?",
    "Fasse mir die wichtigsten Nachrichten von heute zusammen.",
    "Ich brauche noch Milch, Brot und Eier auf der Einkaufsliste.",
    "Was bedeutet das Wort nachhaltig?",
    "Stell einen Wecker für morgen früh um sieben.",
    "Wer hat die Glühbirne erfunden?",
    "Übersetze guten Morgen ins Englische.",
    "Starte bitte das Spiel, das ich gestern gespielt habe.",
    "Wie viele Kalorien hat ein Apfel?",
    "Schalte den Computer in einer Stunde aus.",
    "Danke, das war alles für den Moment.",
]


def vereinfachen(text: str) -> str:
    """Gross, klein, Satzzeichen und scharfes S zaehlen beim Vergleich nicht."""
    text = text.lower().replace("ß", "ss").replace("-", " ")
    text = re.sub(r"[^\w\s]", "", text)
    return " ".join(text.split())


def main() -> None:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    ordner = Path(f"data/audio/erkennung_{stamp}")
    ordner.mkdir(parents=True, exist_ok=True)
    protokoll = Path(f"data/logs/erkennung_{stamp}.txt")
    protokoll.parent.mkdir(parents=True, exist_ok=True)

    print("Lade Modelle, das dauert ein paar Sekunden ...")
    audio._vad_modell()
    stt.laden()

    treffer, fehler, zeiten = 0, [], []
    for nr, satz in enumerate(SAETZE, 1):
        print(f"\n[{nr}/20] Lies vor:  {satz}")
        input("        Enter druecken, dann lesen ...")
        pcm = audio.aufnehmen_bis_stille()
        if not pcm:
            print("        Nichts gehoert. Zaehlt als Fehler.")
            fehler.append((nr, satz, "(nichts gehoert)"))
            continue
        with wave.open(str(ordner / f"satz_{nr:02d}.wav"), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(config.SAMPLERATE)
            f.writeframes(pcm)

        t = time.perf_counter()
        text = stt.erkennen(pcm)
        dauer = time.perf_counter() - t
        zeiten.append(dauer)

        if vereinfachen(text) == vereinfachen(satz):
            treffer += 1
            print(f"        RICHTIG   ({dauer:.2f} s)")
            continue
        # Wortgleich ist es nicht. Zaehlt trotzdem, wenn die Bedeutung stimmt.
        print(f"        erkannt:  {text}")
        antwort = input("        Stimmt die Bedeutung trotzdem? (j/n) ").strip().lower()
        if antwort.startswith("j"):
            treffer += 1
            print(f"        RICHTIG, Bedeutung stimmt   ({dauer:.2f} s)")
        else:
            fehler.append((nr, satz, text))
            print(f"        FALSCH    ({dauer:.2f} s)")

    zeilen = [
        f"Modell: {config.STT_MODELL} auf {config.STT_GERAET}",
        f"Richtig: {treffer} von {len(SAETZE)}  (Ziel: 19)",
        f"Erkennung dauerte im Schnitt {sum(zeiten) / max(len(zeiten), 1):.2f} s, "
        f"am laengsten {max(zeiten, default=0):.2f} s",
        "",
        "Fehler:",
    ] + [f"  {nr:2d}. gesagt:   {s}\n      erkannt:  {e}" for nr, s, e in fehler]
    ergebnis = "\n".join(zeilen)
    protokoll.write_text(ergebnis, encoding="utf-8")
    print("\n" + "=" * 50 + "\n" + ergebnis)
    print(f"\nGespeichert: {protokoll.resolve()}")


if __name__ == "__main__":
    main()
