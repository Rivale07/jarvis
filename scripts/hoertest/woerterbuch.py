"""Hoerproben zum Aussprache Woerterbuch mit Thorsten (Schritt 7).

Pro Eintrag in data/aussprache.txt ein kurzer deutscher Satz in drei Varianten:
ohne Woerterbuch, mit Umschreibung, mit Lautschrift. Beide Varianten werden aus der Datei
gelesen, egal welche gerade aktiv ist. Ergebnis: data/hoerproben_woerterbuch/index.html
  .\\.venv\\Scripts\\python.exe scripts\\hoertest\\woerterbuch.py
"""
import html
import re
import sys

import gemeinsam
from backend import config, tts

ZIEL = gemeinsam.PROJEKT / "data" / "hoerproben_woerterbuch"

SAETZE = {
    "Claude Code": "Mit Claude Code baust du das in einer Stunde.",
    "Claude": "Claude hat dir die Antwort schon geschickt.",
    "Huffman": "Die Huffman-Codierung spart Platz beim Speichern.",
    "JavaScript": "Die Webseite braucht dafür etwas JavaScript.",
    "Python": "Das Skript ist in Python geschrieben.",
    "Router": "Starte bitte den Router einmal neu.",
    "GitHub": "Der Code liegt auf GitHub.",
    "YouTube": "Dazu gibt es ein gutes Video auf YouTube.",
    "Cloud": "Deine Fotos liegen in der Cloud.",
    "Update": "Nach dem Update läuft alles wieder.",
    "Server": "Der Server antwortet gerade nicht.",
    "Deployment": "Das Deployment ist um drei Uhr fertig.",
    "Pull Request": "Ich habe den Pull Request geprüft.",
    "Browser": "Öffne die Seite in deinem Browser.",
    "Download": "Der Download dauert noch zwei Minuten.",
    "Software": "Diese Software kostet nichts.",
    "Docker": "Das läuft in einem Docker Container.",
    "Linux": "Auf dem Server läuft Linux.",
    "Windows": "Unter Windows geht das mit einem Rechtsklick.",
    "Backup": "Mach vorher ein Backup von deinen Dateien.",
    "Firewall": "Die Firewall blockiert diese Verbindung.",
}


def eintraege() -> dict[str, dict[str, str]]:
    """Wort -> {"umschrift": ..., "laut": ...} aus der Datei, aktive und auskommentierte Zeilen."""
    aus: dict[str, dict[str, str]] = {}
    for zeile in config.AUSSPRACHE_DATEI.read_text(encoding="utf-8").splitlines():
        z = zeile.strip().lstrip("#").strip()
        m = re.fullmatch(r"([^=:]+?)\s*=\s*(.+?)(\s{2,}#.*)?", z)
        if not m:
            continue
        wort, sprich = m.group(1).strip(), m.group(2).strip()
        if wort not in SAETZE:
            continue
        aus.setdefault(wort, {})["laut" if sprich.startswith("[[") else "umschrift"] = sprich
    return aus


def ersetzen(satz: str, wort: str, durch: str) -> str:
    return re.sub(rf"(?<!\w){re.escape(wort)}", durch, satz, flags=re.IGNORECASE)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    stimme = tts._umsetzung()
    stimme.laden()
    zeilen = []
    for nr, (wort, varianten) in enumerate(eintraege().items(), 1):
        satz = SAETZE[wort]
        dateien = {}
        for art, text in (("ohne", satz),
                          ("umschrift", ersetzen(satz, wort, varianten.get("umschrift", wort))),
                          ("laut", ersetzen(satz, wort, varianten.get("laut", wort)))):
            ton, rate = stimme.erzeugen(text)       # direkt, ohne das aktive Woerterbuch
            name = f"{nr:02d}_{re.sub(r'\W', '_', wort)}_{art}.wav"
            gemeinsam.speichern(ZIEL / name, ton, rate)
            dateien[art] = name
        zeilen.append((wort, satz, varianten, dateien))
        print(f"{wort}: {varianten}")

    teile = ["<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Hörproben Wörterbuch</title>",
             "<style>body{font-family:Segoe UI,sans-serif;background:#111;color:#ddd;margin:20px}"
             "table{border-collapse:collapse}td,th{border:1px solid #333;padding:6px;vertical-align:top}"
             "th{background:#1d1d1d}audio{width:200px}small{opacity:.7;font-family:Consolas,monospace}</style>"
             "</head><body><h1>Aussprache Wörterbuch, Thorsten</h1>",
             "<p>Pro Begriff derselbe Satz in drei Varianten. Umschalten pro Wort in "
             "<code>data\\aussprache.txt</code> (Anleitung oben in der Datei).</p>",
             "<table><tr><th>Begriff</th><th>Satz</th><th>ohne Wörterbuch</th><th>Umschreibung</th>"
             "<th>Lautschrift</th></tr>"]
    for wort, satz, varianten, dateien in zeilen:
        teile.append(f"<tr><td><b>{html.escape(wort)}</b></td><td>{html.escape(satz)}</td>")
        for art in ("ohne", "umschrift", "laut"):
            unter = "" if art == "ohne" else f"<br><small>{html.escape(varianten.get(art, '–'))}</small>"
            teile.append(f"<td><audio controls preload='none' src='{dateien[art]}'></audio>{unter}</td>")
        teile.append("</tr>")
    teile.append("</table></body></html>")
    (ZIEL / "index.html").write_text("\n".join(teile), encoding="utf-8")
    print(f"\n{len(zeilen)} Begriffe, Seite: {ZIEL / 'index.html'}")


if __name__ == "__main__":
    main()
