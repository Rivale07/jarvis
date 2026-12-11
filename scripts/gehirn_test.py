"""Test fuer die zwei Gehirne.

Seit 6g (2026-12-02) entscheidet Haiku selbst, ob er an Sonnet abgibt. Die Wahltests laufen darum
echt mit Claude (getippt, wie im Fenster), nicht mehr offline gegen Regeln.

  .\\.venv\\Scripts\\python.exe -m scripts.gehirn_test blind   Wahltest A3, Olivers 20 blinde Fragen, dazu Zeiten der Abgabe
  .\\.venv\\Scripts\\python.exe -m scripts.gehirn_test fremd   Wahltest A2, 18 Fragen von Oliver
  .\\.venv\\Scripts\\python.exe -m scripts.gehirn_test wahl    Wahltest A, 35 eigene Fragen
  .\\.venv\\Scripts\\python.exe -m scripts.gehirn_test echt    Test B: echte Antworten, Zeiten, Ketten ueber einen Wechsel

Die Ergebnisse werden an docs/testlaeufe.md angehaengt (bis 9a: testliste.md).
"""

import json
import sys
import time
from pathlib import Path

from backend import config

TESTLISTE = Path("docs/testlaeufe.md")
H, S = "schnell", "stark"

# Test A: eigene Fragen, Gehirn vorher festgelegt
EIGENE = [
    ("Hallo, wie geht's dir?", H), ("Danke dir.", H), ("Wie spät ist es?", H),
    ("Welcher Wochentag ist übermorgen?", H), ("Was ist die Hauptstadt von Kanada?", H),
    ("Wie viel ist 17 mal 23?", H), ("Wie viele Bit hat ein Byte?", H), ("Wofür steht DNS?", H),
    ("Was heisst Verschlüsselung auf Englisch?", H), ("Welcher Port ist der Standard für HTTPS?", H),
    ("Mit welchem PowerShell Befehl liste ich die Dateien in einem Ordner auf?", H),
    ("Wie schreibe ich in Python eine leere Liste?", H), ("Erzähl mir einen kurzen Witz.", H),
    ("Kurz: was ist ein Router?", H), ("Wie lange koche ich ein Ei weich?", H), ("Gute Nacht, Jarvis.", H),
    ("Was ist ein Byte?", H),
    ("Erklär mir, wie die Huffman-Codierung funktioniert.", S),
    ("Was ist der Unterschied zwischen verlustfreier und verlustbehafteter Kompression, mit Beispielen?", S),
    ("Wie funktioniert asymmetrische Verschlüsselung, und warum braucht man trotzdem symmetrische?", S),
    ("Vergleich IaaS, PaaS und SaaS und sag mir, was für ein kleines Schulprojekt passt.", S),
    ("Was passiert alles, wenn ich im Browser eine Webseite aufrufe, von DNS bis TCP?", S),
    ("Wie rechne ich aus, wie viele Hosts ein /26 Netz hat?", S),
    ("Mach mir einen Lernplan für die Netzwerk-Prüfung in zwei Wochen.", S),
    ("Soll ich nach der Lehre die BMS machen oder direkt arbeiten?", S),
    ("Soll ich für mein Projekt Python oder PowerShell nehmen?", S),
    ("Schreib mir ein PowerShell Skript, das Dateien älter als 30 Tage löscht.", S),
    ('Warum kommt in Python der Fehler "list index out of range"?', S),
    ("Wie funktioniert Base64, und warum ist das keine Verschlüsselung?", S),
    ("Erklär mir den Unterschied zwischen Hashing und Verschlüsselung.", S),
    ("Plane mir die Woche: Schule Montag und Mittwoch, dreimal Training.", S),
    ("Denk gründlich: neuer Laptop oder meinen alten aufrüsten?", S),
    ("Grosses Gehirn: wie viele Planeten hat das Sonnensystem?", S),
    ("Was sind die Vor- und Nachteile von Cloud-Speicher gegenüber einer eigenen NAS?", S),
    ("Wie geht's dir heute so?", H),
]

# Test A2: Olivers Fragen. Die Regeln werden NICHT an diese Fragen angepasst.
FREMDE = [
    ("Jo, was geht?", H), ("Wie viel Uhr haben wir?", H), ("Rechne mal 15 Prozent von 240.", H),
    ("Was ist eine IP-Adresse?", H), ("Wieso ist mein WLAN am Abend immer so langsam?", S),
    ("Wie heisst der Befehl, um in Linux den aktuellen Ordner anzuzeigen?", H),
    ("Ich check nicht, wie Subnetting funktioniert, kannst du mir das so erklären, dass ich es kapiere?", S),
    ("Lohnt sich ein zweiter Monitor zum Lernen?", S), ("Was ist besser fürs Gaming, AMD oder Intel?", S),
    ("Welcher Wochentag ist der 1. Dezember?", H),
    ("Fass mir zusammen, was ein Hypervisor macht und wann man Typ 1 oder Typ 2 nimmt.", S),
    ("Wie lange hat die Migros heute offen?", H),
    ("Mein Python Skript sagt KeyError, was heisst das und wie fix ich das?", S),
    ("Wie schreibt man Rhythmus?", H),
    ("Was würdest du machen: Geld für Ferien sparen oder eine neue Grafikkarte kaufen?", S),
    ("Okay danke, passt.", H),
    ("Kannst du mir Schritt für Schritt zeigen, wie ich in Windows eine geplante Aufgabe erstelle?", S),
    ("Wie viele Kilometer sind es ungefähr von St. Gallen nach Zürich?", H),
]

# Test A3: Olivers blinde Fragen vom 2026-11-30. Erster Lauf vor jeder Regelaenderung.
# Die Regeln werden NICHT an diese Saetze angepasst, nur allgemein verbessert.
BLIND = [
    ("Was geht ab?", H), ("Wie viel sind 3 Prozent von 1250?", H),
    ("Wie heisst der Befehl für die IP Konfiguration in Windows?", H),
    ("Schreib mir eine Geschichte über einen Hacker, der sich selbst aussperrt.", S),
    ("Was ist der Sinn von VLANs in einem Firmennetz?", S), ("Was steht morgen auf meinem Plan?", H),
    ("Wie baue ich ein kleines Heimnetz mit NAS und eigenem WLAN für Gäste auf?", S),
    ("Auf welchen Wochentag fällt Weihnachten?", H),
    ("Ist es schlau, die Lehre abzubrechen und direkt zu studieren?", S),
    ("Wie heisst die Hauptstadt von Neuseeland?", H),
    ("Ich hab heute im Test keinen einzigen Fehler gemacht.", H),
    ("Wie unterscheiden sich IPv4 und IPv6?", S),
    ("Was meinst du, Mac oder Windows Laptop für meine Lehre?", S), ("Danke, Mann.", H),
    ("Wie rechne ich Fahrenheit in Celsius um?", H),
    ("Kannst du mir helfen, ein Referat über erneuerbare Energien zu gliedern?", S),
    ("Wie viel Uhr ist es in New York?", H),
    ("Hilf mir, einen Text für meine Bewerbung zu schreiben.", S),
    ("Was heisst Schraubenzieher auf Englisch?", H),
    ("Fehlt in diesem Satz ein Komma: Ich glaube dass es regnet?", H),
]

# Alltag und Gegenproben (2026-11-30). Dritter Wert: Gehirn der zuletzt unterbrochenen Antwort.
# Die ersten stammen aus Olivers Test mit echter Stimme, die Gegenproben schrieb ich selbst
# NACH den Regelaenderungen, mit anderen Worten als im Blindtest. Darum auch optimistisch.
ALLTAG = [
    ("Bitte erstelle mir mal kurz ein wirklich durchdachtes, mit Sinn befülltes Gedicht.", S),
    ("Erstelle mir ein Gedicht und lies es vor.", S),
    ("Okay, danke. Aber wie funktioniert das bei Bildern?", S),
    ("Sorry, ich hab dich unterbrochen. Mach weiter.", S, S),
    ("Mach weiter.", H, H), ("Erzähl weiter.", S, S), ("Fahr fort.", S, S), ("Weiter bitte.", S, S),
    ("Mach weiter.", H), ("Danke, du bist echt gut.", H),
    ("Wozu braucht man einen Proxy?", S), ("Was steht heute in meinem Stundenplan?", H),
    ("Ich habe einen Fehler gemacht, sorry.", H), ("Wie richte ich zu Hause ein VPN ein?", S),
    ("Schreib mir eine kurze Rede für den Geburtstag meiner Mutter.", S),
    ("Rechne 5 Meilen in Kilometer um.", H), ("Was hältst du von Linux als Hauptsystem?", S),
    ("Wäre es klug, jetzt schon für ein Auto zu sparen?", S), ("Was meinst du damit?", H),
    ("Wie lang ist der Rhein?", H), ("Python sagt, da kommt ein Fehler in Zeile 3.", S),
    # Olivers Alltag, zweite Runde (echte Fehler, Regeln danach allgemein angepasst)
    ("Ich überlege gerade, was ich dir sagen könnte. Kannst du mir mal sagen, was früher auf YouTube "
     "richtig der Kracher war?", H),
    ("Okay, ich sehe es jetzt vor mir. Ja, ist nervig, wenn du mir jetzt das alles vorliest. Aber ja, Kurs "
     "dafür. Okay, starten wir mit meiner ersten Frage. Und zwar, wie viele Tage sind es bis Weihnachten?", H),
    ("wie kann ich meinen pc von a bis z auf ihren durchchecken", S),
    ("Erklär mir mal kurz den Unterschied zwischen einem Array und einer verketteten Liste.", S),
    # Gegenproben zum Kern der Frage (selbst geschrieben)
    ("Mein Skript wirft einen KeyError. Was heisst das?", S),
    ("Ich hab da so eine Idee, aber egal. Wie spät ist es?", H),
    ("Okay, also, ich hab mir überlegt, ob ich vielleicht das Studium abbrechen soll. Was meinst du?", S),
    ("Wie kann ich meinen Router absichern?", S),
]


# Test B: Haiku Fragen ohne Wechsel (so wie heute), Sonnet Fragen, Ketten ueber einen Wechsel
HAIKU_ZEIT = ["Wie spät ist es?", "Was ist die Hauptstadt von Kanada?", "Wie viel ist 17 mal 23?",
              "Wofür steht DNS?", "Welcher Port ist der Standard für HTTPS?", "Wie viele Bit hat ein Byte?",
              "Erzähl mir einen kurzen Witz.", "Wie geht's dir heute so?"]
SONNET_ZEIT = ["Wie funktioniert asymmetrische Verschlüsselung, und warum braucht man trotzdem symmetrische?",
               "Soll ich für mein Projekt Python oder PowerShell nehmen?",
               'Warum kommt in Python der Fehler "list index out of range"?']


def _hat(text: str, *muster) -> bool:
    import re
    return any(re.search(m, text.lower()) for m in muster)


def _gemeinsam(a: str, b: str) -> int:
    """Wie viele laengere Woerter zwei Texte gemeinsam haben."""
    import re
    w = lambda t: {x for x in re.findall(r"\w{6,}", t.lower())}
    return len(w(a) & w(b))


# Ketten: (Frage, erwartetes Gehirn), Pruefung der letzten Antwort
KETTEN = [
    ("K1 Australien", [("Was ist die Hauptstadt von Australien?", H),
                       ("Denk gründlich: warum gerade diese Stadt und nicht Sydney?", S),
                       ("Und wie viele Einwohner hat sie ungefähr?", H)],
     lambda a: _hat(a[-1], r"canberra", r"\b[3-5]\d\d[ .'’]?000\b", r"halbe million", r"tausend")),
    ("K2 AES", [("Erklär mir, wie AES funktioniert.", S),
                ("Kurz: wie lang kann der Schlüssel sein?", H)],
     lambda a: _hat(a[-1], r"128", r"192", r"256")),
    ("K3 Lernplan", [("Mach mir einen Lernplan für Netzwerktechnik, drei Tage.", S),
                     ("Kurz: was war nochmal am ersten Tag dran?", H)],
     lambda a: _gemeinsam(a[-1], a[-2]) >= 2),
    ("K4 Projekt", [("Merk dir: mein Projekt heisst Atlas.", H),
                    ("Denk gründlich: wie heisst mein Projekt, und welche Sprache würdest du dafür nehmen?", S)],
     lambda a: _hat(a[-1], r"atlas")),
    ("K5 automatisch", [("Was ist eine Firewall?", H),
                        ("Erklär mir, wie eine Firewall entscheidet, was durchdarf.", S),
                        ("Danke. Wie heisst die Firewall von Windows?", H)],
     lambda a: _hat(a[-1], r"defender", r"windows[- ]firewall")),
]


async def echt() -> None:
    """Startet Jarvis im Testmodus und stellt die Fragen getippt, wie im Fenster."""
    import asyncio
    import statistics

    from backend import audio, main
    from scripts.ablauf_test import Fenster
    import scripts.ablauf_test as at

    config.AUSGABE_STUMM = True
    config.FOLGEFRAGE_S = 0          # getippte Fragen direkt hintereinander, ohne 8 s Warten
    config.WS_PORT = at.PORT = 8795
    at._test_gedaechtnis()          # nie Olivers echtes Gedaechtnis
    audio.test_modus()
    bereit = asyncio.Event()
    jarvis = asyncio.create_task(main.dienst(fenster=False, taste=False, bereit=bereit, mit_tray=False))
    await bereit.wait()
    f = Fenster()
    leser = asyncio.create_task(f.lesen())
    await asyncio.sleep(1)
    from websockets.asyncio.client import connect
    sender = await connect(f"ws://127.0.0.1:{at.PORT}")

    async def abholen():
        # Auch diese Verbindung bekommt alle Nachrichten. Ungelesen laeuft sie voll und wird getrennt.
        async for _ in sender:
            pass
    abholer = asyncio.create_task(abholen())
    # Warten, bis beide Gehirne aufgewaermt sind (die echten Fragen warten sonst ohnehin)
    await asyncio.sleep(15)

    async def fragen(text: str) -> dict:
        m = f.marke()
        await sender.send(json.dumps({"typ": "text", "text": text}))
        z = await f.warten(m, lambda d: d["typ"] in ("zeiten", "fehler"), 90)
        start = next((d for d in f.ab(m, "antwort_start")), {})
        antwort = "".join(d["text"] for d in f.ab(m, "antwort_stueck"))
        await f.zustand(m, "wartet", 10)
        while main.ablauf.jetzt() != "wartet":
            await asyncio.sleep(0.1)
        return {"frage": text, "gehirn": start.get("gehirn"), "grund": start.get("grund"),
                "antwort": antwort, "claude": z and z.get("claude"), "gesamt": z and z.get("gesamt"),
}

    zeilen = [f"\n### Test B (echt mit Claude), {time.strftime('%Y-%m-%d %H:%M')}\n"]
    alle = []

    print("Haiku ohne Wechsel ...")
    haiku = [await fragen(q) for q in HAIKU_ZEIT]
    print("Sonnet ...")
    sonnet = [await fragen(q) for q in SONNET_ZEIT]
    print("Haiku direkt nach Sonnet ...")
    haiku_nach = [await fragen("Wie viel ist 12 mal 12?")]
    alle += haiku + sonnet + haiku_nach

    def mittel(liste, feld):
        werte = [r[feld] for r in liste if r[feld] is not None]
        return f"{statistics.median(werte):.2f} s" if werte else "?"

    zeilen += ["| Gruppe | Fragen | erstes Wort von Claude (Median) | bis zum ersten Ton (Median) |",
               "|---|---|---|---|",
               f"| Haiku ohne Wechsel | {len(haiku)} | {mittel(haiku, 'claude')} | {mittel(haiku, 'gesamt')} |",
               f"| Haiku direkt nach Sonnet | {len(haiku_nach)} | {mittel(haiku_nach, 'claude')} | "
               f"{mittel(haiku_nach, 'gesamt')} |",
               f"| Sonnet | {len(sonnet)} | {mittel(sonnet, 'claude')} | {mittel(sonnet, 'gesamt')} |", ""]

    zeilen += ["| Kette | Gehirne (soll → ist) | Zusammenhang | letzte Antwort |", "|---|---|---|---|"]
    ketten_ok = 0
    for titel, schritte, pruefen in KETTEN:
        print(titel, "...")
        ergebnisse = [await fragen(q) for q, _ in schritte]
        alle += ergebnisse
        soll = " ".join(name(g) for _, g in schritte)
        ist = " ".join(r["gehirn"] or "?" for r in ergebnisse)
        ok = pruefen([r["antwort"] for r in ergebnisse])
        ketten_ok += ok
        zeilen.append(f"| {titel} | {soll} → {ist} | {'OK' if ok else '**FEHLT**'} | "
                      f"{ergebnisse[-1]['antwort'][:160].replace('|', '/')} |")
    zeilen.append(f"\n**Ketten mit Zusammenhang: {ketten_ok} von {len(KETTEN)}**\n")

    zeilen += ["<details><summary>Alle Antworten</summary>\n", "| Frage | Gehirn | Claude | Ton | Antwort |",
               "|---|---|---|---|---|"]
    for r in alle:
        zeilen.append(f"| {r['frage']} | {r['gehirn']} ({r['grund']}) | {r['claude']} | {r['gesamt']} | "
                      f"{r['antwort'][:200].replace('|', '/').replace(chr(10), ' ')} |")
    zeilen.append("\n</details>\n")
    text = "\n".join(zeilen)
    print(text)
    eintragen(text)
    abholer.cancel()
    await sender.close()
    leser.cancel()
    jarvis.cancel()


def name(gehirn: str) -> str:
    return config.GEHIRNE[gehirn].capitalize()


async def _jarvis(port: int):
    """Startet Jarvis im Testmodus. Gibt (fragen, aufraeumen) zurueck. fragen(text) tippt eine Frage
    wie im Fenster und liefert das Gehirn, das am Ende geantwortet hat (nach einer Abgabe Sonnet)."""
    import asyncio

    from backend import audio, main
    from scripts.ablauf_test import Fenster
    import scripts.ablauf_test as at

    config.AUSGABE_STUMM = True
    config.FOLGEFRAGE_S = 0
    config.WS_PORT = at.PORT = port
    at._test_gedaechtnis()          # nie Olivers echtes Gedaechtnis
    audio.test_modus()
    bereit = asyncio.Event()
    jarvis = asyncio.create_task(main.dienst(fenster=False, taste=False, bereit=bereit, mit_tray=False))
    await bereit.wait()
    f = Fenster()
    leser = asyncio.create_task(f.lesen())
    await asyncio.sleep(1)
    from websockets.asyncio.client import connect
    sender = await connect(f"ws://127.0.0.1:{port}")

    async def abholen():
        async for _ in sender:
            pass
    abholer = asyncio.create_task(abholen())
    await asyncio.sleep(15)          # beide Gehirne aufwaermen lassen

    async def fragen(text: str) -> dict:
        m = f.marke()
        await sender.send(json.dumps({"typ": "text", "text": text}))
        z = await f.warten(m, lambda d: d["typ"] in ("zeiten", "fehler"), 120)
        start = next((d for d in f.ab(m, "antwort_start")), {})
        wechsel = f.ab(m, "antwort_gehirn")
        antwort = "".join(d["text"] for d in f.ab(m, "antwort_stueck"))
        await f.zustand(m, "wartet", 10)
        while main.ablauf.jetzt() != "wartet":
            await asyncio.sleep(0.1)
        return {"frage": text, "gehirn": (wechsel[-1] if wechsel else start).get("gehirn"),
                "grund": (wechsel[-1] if wechsel else start).get("grund"), "antwort": antwort,
                "claude": z and z.get("claude"), "gesamt": z and z.get("gesamt"),
                "abgabe": z and z.get("abgabe")}

    async def aufraeumen():
        abholer.cancel()
        await sender.close()
        leser.cancel()
        jarvis.cancel()

    return fragen, aufraeumen


async def wahltest(fragen_liste, titel: str, ziel: int, vergleich: str = "") -> None:
    """Stellt die Fragen echt und zaehlt, wie oft am Ende das richtige Gehirn geantwortet hat.
    Misst dazu, was das Abgeben kostet: erstes Wort von Claude bei Abgabe gegen Sonnet direkt."""
    import statistics
    fragen, aufraeumen = await _jarvis(8796)
    ergebnisse = []
    for frage, soll, *_ in fragen_liste:
        r = await fragen(frage)
        r["soll"] = name(soll)
        ergebnisse.append(r)
        print(f"{r['soll']:7} {r['gehirn']!s:7} {frage}")
    direkt = [await fragen(f"Denk gründlich: {q}") for q in SONNET_ZEIT]
    await aufraeumen()
    richtig = sum(r["gehirn"] == r["soll"] for r in ergebnisse)
    abgegeben = [r for r in ergebnisse if r["abgabe"] is not None]

    def median(liste, feld):
        werte = [r[feld] for r in liste if r[feld] is not None]
        return f"{statistics.median(werte):.2f} s" if werte else "?"

    zeilen = [f"\n### {titel}, {time.strftime('%Y-%m-%d %H:%M')}\n",
              f"**{richtig} von {len(ergebnisse)} richtig** (Ziel {ziel}){vergleich}. Echt mit Claude, Haiku "
              "entscheidet selbst.\n",
              f"Abgabe: {len(abgegeben)} mal, entschieden nach {median(abgegeben, 'abgabe')} (Median). Erstes Wort "
              f"von Claude bei Abgabe {median(abgegeben, 'claude')}, Sonnet direkt ({len(direkt)} Fragen mit "
              f"\"Denk gründlich\") {median(direkt, 'claude')}. Bis zum ersten Ton: Abgabe "
              f"{median(abgegeben, 'gesamt')}, direkt {median(direkt, 'gesamt')}.\n",
              "| # | Frage | richtig | geantwortet | erstes Wort | Antwort |", "|---|---|---|---|---|---|"]
    for nr, r in enumerate(ergebnisse, 1):
        zeilen.append(f"| {nr} | {r['frage']} | {r['soll']} | {r['gehirn']} ({r['grund']}) "
                      f"{'OK' if r['gehirn'] == r['soll'] else '**FALSCH**'} | {r['claude']} s | "
                      f"{r['antwort'][:120].replace('|', '/').replace(chr(10), ' ')} |")
    text = "\n".join(zeilen) + "\n"
    print(text)
    eintragen(text)


def eintragen(text: str) -> None:
    inhalt = TESTLISTE.read_text(encoding="utf-8")
    marke = "## Zwei Gehirne: Testläufe"
    if marke not in inhalt:
        inhalt += f"\n{marke}\n\nErzeugt von `scripts/gehirn_test.py`. Neueste unten.\n"
    TESTLISTE.write_text(inhalt + text, encoding="utf-8")


def main() -> None:
    import asyncio
    sys.stdout.reconfigure(encoding="utf-8")
    was = sys.argv[1] if len(sys.argv) > 1 else "blind"
    if was == "blind":
        asyncio.run(wahltest(BLIND, "Wahltest A3 echt, Haiku entscheidet selbst (Olivers 20 blinde Fragen)", 18,
                             " (vorher mit Stichwortregeln: 9 von 20 im ersten blinden Lauf)"))
    elif was == "fremd":
        asyncio.run(wahltest(FREMDE, "Wahltest A2 echt, Haiku entscheidet selbst (18 Fragen von Oliver)", 16))
    elif was == "wahl":
        asyncio.run(wahltest(EIGENE, "Wahltest A echt, Haiku entscheidet selbst (35 eigene Fragen)", 32))
    elif was == "echt":
        asyncio.run(echt())


if __name__ == "__main__":
    main()
