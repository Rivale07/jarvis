"""Gedaechtnis sichtbar (9b): was der Schreiber oder der Editor geaendert hat, mit Rueckgaengig.

Jede Aenderung an Gedaechtnis oder Notizen wird hier festgehalten, erst nachdem sie wirklich gespeichert ist:
  - die vorherigen Fassungen der geaenderten Dateien liegen in privat/fassungen/ (nie im Repository),
    hoechstens config.FASSUNGEN_PRO_DATEI pro Datei, die aeltesten fallen weg
  - eine kurze Liste der letzten Aenderungen (aenderungen.json) mit vorher und nachher, fuer die Anzeige
    in der App ("Gemerkt: ich.md", Klick zeigt vorher und nachher)

Rueckgaengig gibt es fuer die letzte Aenderung. Es geht nur, wenn die Dateien seither nicht weiter geaendert
wurden (sonst wuerde es eine neuere Aenderung ueberschreiben) und der Schreiber gerade nicht laeuft. Die
Uebersicht gehoert mit zur Aenderung und wird mit zurueckgestellt. Jedes Rueckgaengig steht im Protokoll.
"""

import json
import re
import threading
import time
from pathlib import Path

from backend import config, protokoll

LISTE_MAX = 50
_lock = threading.Lock()


def _ordner() -> Path:
    return Path(config.FASSUNGEN_ORDNER)


def _liste_datei() -> Path:
    return _ordner() / "aenderungen.json"


def _liste() -> list[dict]:
    try:
        daten = json.loads(_liste_datei().read_text(encoding="utf-8"))
        return daten if isinstance(daten, list) else []
    except Exception:
        return []


def _liste_speichern(liste: list[dict]) -> None:
    _ordner().mkdir(parents=True, exist_ok=True)
    tmp = _liste_datei().with_suffix(".tmp")
    tmp.write_text(json.dumps(liste[-LISTE_MAX:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_liste_datei())


def _datei(pfad: str) -> Path | None:
    """'gedaechtnis/ich.md' oder 'notizen/ideen.md' (so heissen sie in der App) zum echten Pfad."""
    for vorne, basis in (("gedaechtnis/", config.GEDAECHTNIS_ORDNER), ("notizen/", config.NOTIZEN_ORDNER)):
        if pfad.startswith(vorne):
            basis = Path(basis).resolve()
            datei = (basis / pfad[len(vorne):]).resolve()
            if datei.suffix == ".md" and basis in datei.parents:
                return datei
    return None


def _fassung_ablegen(pfad: str, inhalt: str | None, stempel: str) -> None:
    """Die vorherige Fassung einer Datei aufbewahren (fehlte sie vorher, gibt es nichts aufzubewahren)."""
    if inhalt is None:
        return
    ordner = _ordner() / re.sub(r"[^\w.-]+", "_", pfad)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{stempel}.md").write_text(inhalt, encoding="utf-8")
    alte = sorted(ordner.glob("*.md"))
    for weg in alte[:-config.FASSUNGEN_PRO_DATEI]:
        weg.unlink(missing_ok=True)


def aufnehmen(vorher: dict[str, str], nachher: dict[str, str], wer: str, nr: int | None = None) -> dict | None:
    """Vergleicht zwei Staende (Pfad wie in der App -> Inhalt) und haelt die Aenderung fest.
    Gibt die Aenderung zurueck (fuer die App), None wenn sich nichts geaendert hat."""
    dateien = []
    for pfad in sorted(set(vorher) | set(nachher)):
        alt, neu = vorher.get(pfad), nachher.get(pfad)
        if alt == neu:
            continue
        art = "neu" if alt is None else ("gelöscht" if neu is None else "geändert")
        dateien.append({"pfad": pfad, "art": art, "vorher": alt, "nachher": neu})
    if not dateien:
        return None
    with _lock:
        stempel = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
        for d in dateien:
            _fassung_ablegen(d["pfad"], d["vorher"], stempel)
        aenderung = {"id": stempel, "zeit": time.strftime("%H:%M"), "wer": wer, "nr": nr, "dateien": dateien,
                     "rueckgaengig": False}
        liste = _liste()
        liste.append(aenderung)
        _liste_speichern(liste)
    return aenderung


def nachtragen(vorher: dict[str, str], nachher: dict[str, str]) -> None:
    """Die Uebersicht, die Jarvis nach einer Aenderung nachfuehrt, gehoert zur letzten Aenderung (sonst waere
    sie selbst die letzte und Rueckgaengig ginge nicht mehr)."""
    with _lock:
        liste = _liste()
        if not liste or liste[-1].get("rueckgaengig"):
            return
        letzte = liste[-1]
        for pfad in sorted(set(vorher) | set(nachher)):
            alt, neu = vorher.get(pfad), nachher.get(pfad)
            if alt == neu:
                continue
            eintrag = next((d for d in letzte["dateien"] if d["pfad"] == pfad), None)
            if eintrag is None:
                _fassung_ablegen(pfad, alt, letzte["id"])
                letzte["dateien"].append({"pfad": pfad, "art": "neu" if alt is None else "geändert",
                                          "vorher": alt, "nachher": neu})
            else:
                eintrag["nachher"] = neu
        _liste_speichern(liste)


def fuer_app(aenderung: dict) -> dict:
    """Was die App zeigt: die Dateien ohne die Uebersicht (die fuehrt Jarvis selbst nach)."""
    sichtbar = [d for d in aenderung["dateien"] if not d["pfad"].endswith("uebersicht.md")]
    return {"id": aenderung["id"], "zeit": aenderung["zeit"], "wer": aenderung["wer"], "nr": aenderung.get("nr"),
            "dateien": sichtbar or aenderung["dateien"], "rueckgaengig": aenderung.get("rueckgaengig", False),
            "letzte": letzte_id() == aenderung["id"]}


def letzte_id() -> str | None:
    liste = [a for a in _liste() if not a.get("rueckgaengig")]
    return liste[-1]["id"] if liste else None


def holen(aenderung_id: str) -> dict | None:
    return next((a for a in _liste() if a["id"] == aenderung_id), None)


def _verweigert(meldung: str) -> tuple[bool, str]:
    protokoll.eintrag("Code", f"Rückgängig verweigert: {meldung}")
    return False, meldung


def rueckgaengig(aenderung_id: str, schreiber_laeuft: bool) -> tuple[bool, str]:
    """Stellt die Fassung vor der Aenderung wieder her. Gibt (ok, Meldung) zurueck. Alles kommt ins Protokoll."""
    if schreiber_laeuft:
        return _verweigert("Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.")
    with _lock:
        liste = _liste()
        aenderung = next((a for a in liste if a["id"] == aenderung_id), None)
        if aenderung is None:
            return _verweigert("Diese Änderung kenne ich nicht mehr.")
        if aenderung.get("rueckgaengig"):
            return _verweigert("Schon rückgängig gemacht.")
        offen = [a for a in liste if not a.get("rueckgaengig")]
        if not offen or offen[-1]["id"] != aenderung_id:
            return _verweigert("Rückgängig geht nur für die letzte Änderung. Danach wurde schon wieder etwas geändert.")
        # Nur wenn jede Datei noch genau so ist wie nach der Aenderung (Leerzeilen am Rand zaehlen nicht: der
        # Gedaechtnis Teil liest die Dateien ohne sie)
        for d in aenderung["dateien"]:
            datei = _datei(d["pfad"])
            jetzt = datei.read_text(encoding="utf-8") if datei and datei.is_file() else None
            if (jetzt.strip() if jetzt is not None else None) != (d["nachher"].strip() if d["nachher"] is not None else None):
                return _verweigert(f"{d['pfad']} wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.")
        # die Uebersicht zuletzt, damit sie die neueste Datei ist (sonst haelt der Schreiber sie fuer veraltet)
        for d in sorted(aenderung["dateien"], key=lambda d: d["pfad"].endswith("uebersicht.md")):
            datei = _datei(d["pfad"])
            if d["vorher"] is None:
                datei.unlink(missing_ok=True)
            else:
                datei.parent.mkdir(parents=True, exist_ok=True)
                datei.write_text(d["vorher"].rstrip("\n") + "\n", encoding="utf-8")
        aenderung["rueckgaengig"] = True
        aenderung["rueckgaengig_zeit"] = time.strftime("%H:%M")
        _liste_speichern(liste)
    namen = ", ".join(d["pfad"] for d in aenderung["dateien"])
    protokoll.eintrag("Code", f"Rückgängig ({aenderung['wer']}, {aenderung['zeit']}): {namen} wie vorher")
    return True, "Rückgängig gemacht."
