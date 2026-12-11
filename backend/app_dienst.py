"""Was Jarvis fuer die App tut (9a). Die App selbst (backend/app.py) ist ein eigener kleiner Prozess mit
pywebview, verbunden ueber denselben WebSocket wie frueher das Browserfenster.

Hier:
  - den App Prozess starten, bewachen (nach einem Absturz neu) und beenden
  - Befehle an die App: zeigen, verstecken, umschalten (Tray, Win+Shift+J kommt von der App selbst)
  - Nachrichten der App, die nicht zum Gespraech gehoeren: Einstellungen, Editor, Beenden, Protokoll
  - Pegel vom Mikro beim Zuhoeren, Grafikkarte beschaeftigt (Spiel), Persona neu laden

Die App raet nie selbst, sie zeigt nur, was von hier und von fenster.py kommt.
"""

import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from backend import ablauf, audio, claude_status, config, einstellungen, fassungen, fenster, gedaechtnis, protokoll

WURZEL = Path(__file__).resolve().parent.parent

beenden_aufruf = None          # main.beenden, gesetzt beim Start
_app_ws = None                 # die Steuerverbindung des App Prozesses (Python Seite)
_zeigen_offen: str | None = None   # Befehl, der kommt, sobald die App verbunden ist
_prozess: subprocess.Popen | None = None
_schluss = False
_app_sichtbar = False
_persona_neu = False           # Persona wurde in der App geaendert: Gehirn im naechsten ruhigen Moment neu


# ---------------------------------------------------------------- App Prozess

def _python() -> str:
    """pythonw ohne Konsole, wenn Jarvis selbst ohne Konsole laeuft."""
    return sys.executable


async def app_wachen(zeigen: str | None) -> None:
    """Startet die App und startet sie nach einem Absturz neu (hoechstens 5 Mal in 10 Minuten).
    zeigen: "gross", "leiste" oder None (nur im Tray)."""
    global _prozess, _zeigen_offen
    _zeigen_offen = zeigen
    neustarts: list[float] = []
    while not _schluss:
        befehl = [_python(), "-u", "-m", "backend.app", "--port", str(config.WS_PORT), "--eltern", str(os.getpid())]
        try:
            _prozess = subprocess.Popen(befehl, cwd=WURZEL,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as fehler:
            print(f"App: Start fehlgeschlagen ({fehler})")
            return
        protokoll.eintrag("Code", f"App gestartet (Prozess {_prozess.pid})")
        code = await asyncio.to_thread(_prozess.wait)
        if _schluss:
            return
        protokoll.eintrag("Code", f"App beendet mit Code {code}")
        print(f"App beendet mit Code {code}")
        jetzt = time.monotonic()
        neustarts = [t for t in neustarts if jetzt - t < 600] + [jetzt]
        if len(neustarts) > 5:
            print("App: 5 Abstuerze in 10 Minuten, kein Neustart mehr. Jarvis laeuft ohne App weiter.")
            return
        await asyncio.sleep(2)


def beenden() -> None:
    """Beim Beenden von Jarvis: App schliessen."""
    global _schluss
    _schluss = True
    p = _prozess
    if p is not None and p.poll() is None:
        try:
            p.terminate()
            p.wait(3)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


async def befehl(was: str) -> None:
    """Befehl an die App: "zeigen", "verstecken", "umschalten". Ist sie noch nicht verbunden, kommt er danach."""
    global _zeigen_offen
    if _app_ws is None:
        if was in ("zeigen", "umschalten"):
            _zeigen_offen = "letzte"
        return
    try:
        await _app_ws.send(json.dumps({"typ": "app", "befehl": was}))
    except Exception:
        pass


def befehl_aus_faden(was: str) -> None:
    """Wie befehl, aus einem anderen Faden (Tray)."""
    if fenster.loop is not None:
        fenster.aus_faden(befehl(was))


# ---------------------------------------------------------------- Nachrichten der App

async def nachricht(ws, daten: dict) -> None:
    """Nachrichten aus der App, die nicht zum Gespraech gehoeren (gespraech.verbindung reicht sie weiter)."""
    global _app_ws, _zeigen_offen, _app_sichtbar, _persona_neu
    typ = daten.get("typ")
    if typ == "hallo" and daten.get("rolle") == "app":
        _app_ws = ws
        if ws in fenster.verbunden:
            fenster.verbunden.remove(ws)  # die Steuerverbindung braucht die Anzeige Nachrichten nicht
        await ws.send(json.dumps({"typ": "einstellungen", **_einstellungen_daten()}))
        if _zeigen_offen:
            await ws.send(json.dumps({"typ": "app", "befehl": "zeigen", "ansicht": _zeigen_offen}))
            _zeigen_offen = None
    elif typ == "app_zeigen":                  # zweiter Start von Jarvis, Tray
        await befehl("zeigen")
    elif typ == "sichtbar":
        _app_sichtbar = bool(daten.get("an"))
    elif typ == "einstellungen":
        await ws.send(json.dumps({"typ": "einstellungen", **_einstellungen_daten()}))
    elif typ == "einstellung":
        schluessel, wert = str(daten.get("schluessel")), daten.get("wert")
        ok, meldung = await asyncio.to_thread(einstellungen.setzen, schluessel, wert)
        await ws.send(json.dumps({"typ": "einstellung_ok", "schluessel": schluessel, "ok": ok, "meldung": meldung}))
        await fenster.senden("einstellungen", **_einstellungen_daten())
        if _app_ws is not None and _app_ws is not ws:
            try:
                await _app_ws.send(json.dumps({"typ": "einstellungen", **_einstellungen_daten()}))
            except Exception:
                pass
    elif typ == "editor_liste":
        await ws.send(json.dumps({"typ": "editor_liste", "dateien": editor_liste()}))
    elif typ == "editor_lesen":
        pfad = str(daten.get("pfad", ""))
        datei = _editor_pfad(pfad)
        text = datei.read_text(encoding="utf-8") if datei and datei.is_file() else None
        await ws.send(json.dumps({"typ": "editor_datei", "pfad": pfad, "text": text,
                                  "gesperrt": gedaechtnis.schreiber_laeuft() and pfad != "persona.md",
                                  "fehler": None if text is not None else "Datei nicht gefunden"}))
    elif typ == "editor_speichern":
        pfad, text = str(daten.get("pfad", "")), str(daten.get("text", ""))
        ok, meldung = await asyncio.to_thread(editor_speichern, pfad, text)
        await ws.send(json.dumps({"typ": "editor_gespeichert", "pfad": pfad, "ok": ok, "meldung": meldung}))
        if ok and pfad == "persona.md":
            _persona_neu = True
            await fenster.senden("gehirn_neustart", zustand="wartet",
                                 text="Persona geändert: das Gehirn startet im nächsten ruhigen Moment neu.")
    elif typ == "rueckgaengig":                 # 9b: letzte Aenderung am Gedaechtnis zuruecknehmen
        aenderung_id = str(daten.get("id", ""))
        ok, meldung = await asyncio.to_thread(gedaechtnis.rueckgaengig, aenderung_id)
        await ws.send(json.dumps({"typ": "rueckgaengig_ok", "id": aenderung_id, "ok": ok, "meldung": meldung}))
        if ok:
            await fenster.senden("rueckgaengig_gemacht", id=aenderung_id)
    elif typ == "claude_status":
        await ws.send(json.dumps({"typ": "claude_status", **claude_status.daten()}))
    elif typ == "protokoll_live":
        await asyncio.to_thread(protokoll.live_oeffnen)
    elif typ == "beenden":
        if beenden_aufruf is not None:
            beenden_aufruf()


def getrennt(ws) -> None:
    """Eine Verbindung ist zu (gespraech.verbindung). War es die Steuerverbindung der App, ist die App weg."""
    global _app_ws, _app_sichtbar
    if _app_ws is ws:
        _app_ws, _app_sichtbar = None, False


def _einstellungen_daten() -> dict:
    werte = einstellungen.alle()
    werte["autostart"] = einstellungen.autostart_an()     # die Wahrheit ist die Verknuepfung
    def grenze(v):
        if isinstance(v, tuple):
            return {"min": v[0], "max": v[1]}
        if isinstance(v, list):
            return {"werte": v}
        return {"typ": v.__name__}
    return {"werte": werte, "neustart": sorted(einstellungen.NEUSTART),
            "grenzen": {k: grenze(v) for k, v in einstellungen.GRENZEN.items()}}


# ---------------------------------------------------------------- Editor fuer Persona und Gedaechtnis

def _editor_pfad(pfad: str) -> Path | None:
    """Nur diese Dateien darf der Editor anfassen: privat/persona.md, *.md in Gedaechtnis und Notizen."""
    if pfad == "persona.md":
        return Path(config.PERSONA_DATEI)
    for vorne, basis in (("gedaechtnis/", config.GEDAECHTNIS_ORDNER), ("notizen/", config.NOTIZEN_ORDNER)):
        if pfad.startswith(vorne):
            basis = Path(basis).resolve()
            datei = (basis / pfad[len(vorne):]).resolve()
            if datei.suffix == ".md" and basis in datei.parents:
                return datei
    return None


def editor_liste() -> list[dict]:
    dateien = [{"pfad": "persona.md", "art": "persona"}]
    for vorne, basis, art in (("gedaechtnis/", config.GEDAECHTNIS_ORDNER, "gedaechtnis"),
                              ("notizen/", config.NOTIZEN_ORDNER, "notizen")):
        basis = Path(basis)
        for p in sorted(basis.rglob("*.md")) if basis.is_dir() else []:
            dateien.append({"pfad": vorne + p.relative_to(basis).as_posix(), "art": art})
    return dateien


def editor_speichern(pfad: str, text: str) -> tuple[bool, str]:
    """Speichert eine Datei aus dem Editor. Gedaechtnis und Notizen nur, wenn der Schreiber gerade nicht laeuft
    (gedaechtnis.von_hand_speichern haelt dieselbe Sperre wie der Schreiber)."""
    datei = _editor_pfad(pfad)
    if datei is None or not datei.is_file():
        return False, "Diese Datei darf der Editor nicht speichern."
    if pfad == "persona.md":
        datei.write_text(text, encoding="utf-8")
        protokoll.eintrag("Code", "Persona von Hand in der App geändert")
        return True, "Gespeichert. Das Gehirn startet im nächsten ruhigen Moment neu, damit es wirkt."
    ok = gedaechtnis.von_hand_speichern(datei, text)
    if not ok:
        return False, "Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen."
    protokoll.eintrag("Code", f"Gedächtnis von Hand in der App geändert: {pfad}")
    return True, "Gespeichert."


async def persona_wachen() -> None:
    """Startet das Gehirn neu, sobald die Persona geaendert wurde und gerade kein Gespraech laeuft."""
    global _persona_neu
    from backend import brain, gespraech
    while True:
        await asyncio.sleep(1)
        if not _persona_neu or gespraech._belegt.locked():
            continue
        _persona_neu = False
        await fenster.ereignis("gehirn", "Gehirn startet neu, damit die geänderte Persona wirkt")
        await fenster.senden("gehirn_neustart", zustand="laeuft", text="Gehirn startet neu (Persona) ...")
        await asyncio.to_thread(brain.neu_starten)
        await fenster.senden("gehirn_neustart", zustand="fertig", text="Neue Persona aktiv.")


# ---------------------------------------------------------------- Gemerkt, Limit und Anmeldung (9b)

def einrichten() -> None:
    """Beim Start: Aenderungen am Gedaechtnis und der Stand bei Claude gehen an die App (aus jedem Faden)."""
    gedaechtnis.bei_gemerkt(lambda a: fenster.aus_faden(fenster.senden("gemerkt", **fassungen.fuer_app(a))))
    claude_status.bei_wechsel(lambda d: fenster.aus_faden(fenster.senden("claude_status", **d)))


async def anmeldung_wachen() -> None:
    """Liest beim Start und dann alle paar Stunden, wann die Anmeldung bei Claude ablaeuft (lokal, ohne Claude)."""
    while True:
        await asyncio.to_thread(claude_status.ablauf_pruefen)
        await asyncio.sleep(claude_status.PRUEFEN_S)


# ---------------------------------------------------------------- Pegel und Grafikkarte

async def pegel_senden() -> None:
    """Beim Zuhoeren den Mikro Pegel an die App, fuer das Hologramm (Hoert zu) und die Leiste."""
    while True:
        await asyncio.sleep(config.PEGEL_ALLE_S)
        if fenster.verbunden and ablauf.jetzt() in ("hoert", "folgefrage"):
            await fenster.senden("pegel", quelle="mikro", wert=round(audio.pegel(), 4))


spiel = None                   # 9b: grafikkarte.SpielWaechter, auch fuer den Ablauftest


async def grafik_wachen() -> None:
    """Schaut alle paar Sekunden, ob ein fremdes Programm die Grafikkarte belegt (Spiel). Dann schlaeft das
    Hologramm, bis es vorbei ist. Nur waehrend die App sichtbar ist (versteckt zeichnet sie ohnehin nicht).
    9b: Gezaehlt wird nur fremde Last (backend/grafikkarte.py). Vorher zaehlte die ganze Karte, auch das
    Hologramm selbst, und es schaltete sich alle 10 s selbst aus und wieder an."""
    global spiel
    from backend import grafikkarte
    spiel = grafikkarte.SpielWaechter()
    while True:
        await asyncio.sleep(config.GPU_PRUEFEN_S)
        if not _app_sichtbar and not spiel.spiel:
            continue
        ergebnis = await asyncio.to_thread(grafikkarte.fremde_last)
        wechsel = spiel.schritt(ergebnis)
        if wechsel:
            art, grund = wechsel
            protokoll.eintrag("Code", f"{'Spiel erkannt' if art == 'erkannt' else 'Spiel vorbei'}: {grund}. "
                                      f"Hologramm {'schläft' if art == 'erkannt' else 'wach'}")
            await fenster.senden("grafik", beschaeftigt=art == "erkannt", programm=ergebnis["programm"],
                                 last=ergebnis["programm_last"])
