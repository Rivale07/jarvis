"""Baut die Uebersicht zum Hoertest aus den messung.json Dateien:
  data/hoerproben/UEBERSICHT.md   Tabelle mit allen Messwerten
  data/hoerproben/index.html      alle Hoerproben zum Anhoeren nebeneinander (im Browser oeffnen)
  .\\.venv\\Scripts\\python.exe scripts\\hoertest\\uebersicht.py
"""
import html
import json
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
import gemeinsam

ordner = sorted(p for p in gemeinsam.ZIEL.iterdir() if (p / "messung.json").exists())
messungen = [json.loads((p / "messung.json").read_text(encoding="utf-8")) for p in ordner]


def s(wert):
    return "–" if wert is None else f"{wert:.2f} s".replace(".", ",")


def mb(wert):
    if wert is None or wert < 100:
        return "0 (Prozessor)"
    return f"etwa {round(wert / 100) / 10:.1f} GB".replace(".", ",")


zeilen = ["# Hörtest Stimmen (Schritt 7)", "",
          "Zum Anhören: `data\\hoerproben\\index.html` im Browser öffnen.", "",
          "| Stimme | erstes Stück (bis zum ersten Komma) | ganzer Satz | erstes Tonstück im Fluss | "
          "Grafikspeicher | Beschreibung |", "|---|---|---|---|---|---|"]
for m in messungen:
    speicher = m.get("grafikspeicher_torch_spitze_mb") or m.get("grafikspeicher_mb")
    zeilen.append(f"| {m['stimme']} | {s(m['erstes_stueck_s'])} | {s(m['ganzer_satz_s'])} | "
                  f"{s(m.get('im_fluss_erstes_tonstueck_s'))} | {mb(speicher)} | {m['beschreibung']} |")
(gemeinsam.ZIEL / "UEBERSICHT.md").write_text("\n".join(zeilen) + "\n", encoding="utf-8")

proben = gemeinsam.proben()
teile = ["<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Hörtest Stimmen</title>",
         "<style>body{font-family:Segoe UI,sans-serif;background:#111;color:#ddd;margin:20px}"
         "table{border-collapse:collapse}td,th{border:1px solid #333;padding:6px;vertical-align:top}"
         "th{background:#1d1d1d;position:sticky;top:0}audio{width:210px}.t{max-width:260px;font-size:12px}"
         "small{opacity:.7}</style></head><body><h1>Hörtest Stimmen</h1>",
         "<p>Zeile = Hörprobe, Spalte = Stimme. Mit <b>(Wörterbuch)</b>: Aussprache Wörterbuch angewendet.</p>",
         "<table><tr><th>Text</th>"]
for m in messungen:
    speicher = m.get("grafikspeicher_torch_spitze_mb") or m.get("grafikspeicher_mb")
    erstes = m.get("im_fluss_erstes_tonstueck_s") or m["erstes_stueck_s"]
    teile.append(f"<th>{html.escape(m['stimme'])}<br><small>erster Ton {s(erstes)}<br>{mb(speicher)}</small></th>")
teile.append("</tr>")
for datei, text in proben:
    titel = html.escape(text) + (" <b>(Wörterbuch)</b>" if datei.endswith("_wb") else "")
    teile.append(f"<tr><td class='t'>{titel}</td>")
    for p in ordner:
        wav = p / f"{datei}.wav"
        teile.append(f"<td><audio controls preload='none' src='{p.name}/{wav.name}'></audio></td>"
                     if wav.exists() else "<td>–</td>")
    teile.append("</tr>")
teile.append("</table></body></html>")
(gemeinsam.ZIEL / "index.html").write_text("\n".join(teile), encoding="utf-8")
print("\n".join(zeilen))
