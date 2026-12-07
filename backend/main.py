"""Einstieg. Start: python -m backend.main  (Optionen: --autostart)

Jarvis wartet auf einen Ausloeser (Wake Word, Taste, Fenster), fuehrt dann ein
Gespraech: zuhoeren, erkennen, Claude fragen, vorlesen. Danach je nach Ausgang
weiter: Folgefrage, Unterbrechen durch Reden oder zurueck ins Warten.

Seit 6k nur noch Start, Waechter und Beenden. Der Rest liegt in eigenen Dateien,
Ueberblick in docs/aufbau.md:
  ablauf.py     der zentrale Zustand mit seinen erlaubten Wechseln
  gespraech.py  Gespraech, Ausloeser, Pausieren, Fenster-Verbindung, Mikro, Meldungen
  antworten.py  eine Antwort: fragen, zeigen, vorlesen, mithoeren
  hoeren.py     aufnehmen und den erkannten Text pruefen
  fenster.py    Nachrichten an die Fenster, Zustand anzeigen

Alle offenen Fenster bekommen dieselben Nachrichten. Ohne Fenster laeuft
Jarvis trotzdem (z. B. nach dem Autostart).
"""

import asyncio
import sys
import time
import webbrowser
from pathlib import Path

from websockets.asyncio.server import serve

from backend import antworten, audio, brain, config, fenster as fenster_, gedaechtnis, persona, protokoll, stt
from backend import tray, tts, wakeword
from backend import ablauf, gespraech                         # noqa: F401  (ablauf fuer die Testskripte)
from backend.gespraech import ausloesen, pausieren            # noqa: F401  (auch fuer die Testskripte)
from backend.gespraech import meldung_vom_gedaechtnis as _meldung_vom_gedaechtnis   # noqa: F401  (Ablauftest)
from backend.hoeren import nur_name as _nur_name              # noqa: F401  (Ablauftest)

FENSTER = Path(__file__).resolve().parent.parent / "ui" / "index.html"


def fenster_oeffnen() -> None:
    webbrowser.open(f"{FENSTER.as_uri()}?port={config.WS_PORT}")


_ende: asyncio.Future | None = None


def beenden() -> None:
    """Jarvis sauber beenden. Darf aus jedem Faden aufgerufen werden (z. B. Tray Menue)."""
    if fenster_.loop is not None and _ende is not None:
        fenster_.loop.call_soon_threadsafe(lambda: _ende.done() or _ende.set_result(None))


async def dienst(fenster: bool = True, taste: bool = True, bereit: asyncio.Event | None = None,
                 mit_tray: bool = True) -> None:
    """Laedt alles und laeuft, bis beenden() kommt oder die Aufgabe abgebrochen wird.

    fenster:  Browser Fenster beim Start oeffnen
    taste:    die Taste fuer ueberall einrichten (im Ablauftest aus)
    bereit:   wird gesetzt, sobald Jarvis zuhoert
    mit_tray: Symbol neben der Uhr (im Ablauftest aus)
    """
    global _ende
    fenster_.loop = asyncio.get_running_loop()
    _ende = fenster_.loop.create_future()
    if mit_tray:
        tray.starten(fenster_oeffnen, pausieren, beenden)
    protokoll.aufraeumen()
    protokoll.eintrag("Code", "Jarvis startet", 0)
    print("Lade Modelle und starte Claude ...")
    audio._vad_modell()
    stt.laden()
    tts.laden()
    antworten.notsaetze_erzeugen()
    gespraech.meldungen_einrichten()
    gedaechtnis.bei_meldung(gespraech.meldung_vom_gedaechtnis)
    fenster_.aufgabe(gespraech.meldungen_sagen())
    gedaechtnis.einrichten()
    stt.wortschatz_quelle(lambda: ", ".join(dict.fromkeys(config.STT_WORTSCHATZ + gedaechtnis.namen())))
    brain.bei_werkzeug(antworten.werkzeug_benutzt)
    # Alle Gehirne aufwaermen, das Standardgehirn zuletzt: dann ist es fuer die erste Frage schon eingestellt
    for name in sorted(config.GEHIRNE, key=lambda n: n == config.GEHIRN_STANDARD):
        brain.vorbereiten(config.GEHIRNE[name])
    if taste:
        import keyboard
        keyboard.add_hotkey(config.TASTE_ZUHOEREN, lambda: ausloesen("Taste"))
    if config.WAKEWORD_AN:
        # Das Wake Word hoert auch waehrend einer Aufnahme mit. Ausloesen kann es dann nichts
        # (siehe gespraech._ausloesen_hier), aber so weiss Jarvis, ob nur "Hey Jarvis" gesagt wurde.
        wakeword.starten(lambda: ausloesen("Wake Word"), darf=lambda: not gespraech._pausiert)
    async with serve(gespraech.verbindung, config.WS_HOST, config.WS_PORT):
        print(f"Bereit. Fenster: {FENSTER}")
        print(f"Zuhoeren: Leertaste im Fenster, ueberall {config.TASTE_ZUHOEREN}"
              + (', oder "Hey Jarvis"' if config.WAKEWORD_AN else ""))
        if fenster:
            fenster_oeffnen()
        if bereit is not None:
            bereit.set()
        waechter = asyncio.create_task(gespraech.mikro_wachen())
        try:
            await _ende          # laeuft, bis beenden() kommt
        finally:
            waechter.cancel()
            tray.beenden()
    print("Jarvis beendet.")


LOGDATEI = Path(__file__).resolve().parent.parent / "data" / "logs" / "jarvis.log"


def _laeuft_schon() -> bool:
    """True, wenn schon ein Jarvis laeuft (sein Port ist belegt)."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((config.WS_HOST, config.WS_PORT)) == 0


_mutex = None


def _erster_start() -> bool:
    """True, wenn dies der einzige Jarvis ist. Gilt sofort beim Start, nicht erst wenn er
    fertig geladen hat (Fehler 2026-11-30: dreimal geklickt, waehrend der erste noch lud,
    gab drei Jarvis). Ueber eine benannte Sperre von Windows, sie verschwindet mit dem Prozess."""
    global _mutex
    if sys.platform != "win32":
        return not _laeuft_schon()
    import ctypes
    kernel32 = ctypes.windll.kernel32
    _mutex = kernel32.CreateMutexW(None, False, "Local\\JarvisSprachassistent")
    return kernel32.GetLastError() != 183      # 183 = ERROR_ALREADY_EXISTS


def _in_logdatei(kopf: bool) -> None:
    """Ohne Konsole (pythonw, Autostart) gehen alle Meldungen in data/logs/jarvis.log.
    kopf: die Zeile "=====" mit der Startzeit. Nur der Waechter schreibt sie, nicht Jarvis
    selbst, sonst steht sie bei jedem Start doppelt."""
    from backend.logdatei import Logdatei
    sys.stdout = sys.stderr = Logdatei(LOGDATEI, int(config.LOG_GRENZE_MB * 1024 * 1024))
    if kopf:
        print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} =====")


# Bekannte Absturz Codes von Windows, fuer das Log
_ABSTURZ_CODES = {
    0xC0000374: "Heap kaputt (Speicher eines Programmteils beschaedigt)",
    0xC0000005: "Zugriff auf ungueltigen Speicher",
    0xC000041D: "Fehler in einem Rueckruf von Windows",
    0xC0000409: "Stapel Ueberlauf erkannt",
    0xC00000FD: "Stapel Ueberlauf",
}
_NEUSTARTS_MAX = 5           # so oft innerhalb von _NEUSTARTS_FENSTER_S, danach aufgeben
_NEUSTARTS_FENSTER_S = 600


def _waechter(autostart: bool) -> None:
    """Startet den eigentlichen Jarvis als Kindprozess und startet ihn nach einem Absturz neu.

    Ein Absturz im Audioteil (Heap kaputt, 2026-12-01) reisst den ganzen Prozess mit,
    das kann Python selbst nicht abfangen. Darum ein eigener kleiner Prozess, der nur
    aufpasst. Normales Beenden (Tray) gibt Code 0, dann endet auch der Waechter.
    """
    import subprocess
    neustarts: list[float] = []
    erster = True
    while True:
        befehl = [sys.executable, "-m", "backend.main", "--kind"]
        if autostart or not erster:
            befehl.append("--autostart")      # nach einem Neustart kein neues Browserfenster
        kind = subprocess.Popen(befehl, cwd=Path(__file__).resolve().parent.parent,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if autostart else 0)
        erster = False
        try:
            code = kind.wait()
        except KeyboardInterrupt:
            kind.wait()
            return
        if code == 0:
            return
        code_u = code & 0xFFFFFFFF
        grund = _ABSTURZ_CODES.get(code_u, "unbekannt")
        print(f"\n!!! {time.strftime('%Y-%m-%d %H:%M:%S')} Jarvis abgestuerzt, Code 0x{code_u:08X}: {grund}")
        jetzt = time.monotonic()
        neustarts = [t for t in neustarts if jetzt - t < _NEUSTARTS_FENSTER_S] + [jetzt]
        if len(neustarts) > _NEUSTARTS_MAX:
            print(f"!!! {_NEUSTARTS_MAX} Abstuerze in {_NEUSTARTS_FENSTER_S // 60} Minuten, kein Neustart mehr.")
            return
        print("!!! Starte Jarvis neu.")
        time.sleep(2)


def main() -> None:
    autostart = "--autostart" in sys.argv
    kind = "--kind" in sys.argv
    if autostart or sys.stdout is None:
        _in_logdatei(kopf=not kind)
    if kind:
        _kind(autostart)
        return
    if not _erster_start() or _laeuft_schon():
        # Zweiter Start: beim Autostart still beenden, von Hand das Fenster vom laufenden oeffnen.
        # Laedt der erste noch, verbindet sich das Fenster von selbst, sobald er bereit ist.
        print("Jarvis laeuft schon.")
        if not autostart:
            fenster_oeffnen()
        return
    _waechter(autostart)


def _kind(autostart: bool) -> None:
    """Der eigentliche Jarvis, gestartet und bewacht von _waechter."""
    print("Jarvis startet.")
    print(f"  Erkennung: {config.STT_BACKEND} ({config.STT_MODELL})")
    print(f"  Gehirn:    {config.BRAIN_BACKEND} ({config.GEHIRN_MODELL})")
    print(f"  Stimme:    {config.TTS_BACKEND} ({config.TTS_STIMME.stem})")
    if persona.fehlt():
        print(f"  WARNUNG: {config.PERSONA_DATEI} fehlt oder ist leer. "
              "Jarvis laeuft mit einem kurzen Standard Prompt.")
    else:
        print(f"  Persona:   {config.PERSONA_DATEI}")
    try:
        asyncio.run(dienst(fenster=not autostart))
    except KeyboardInterrupt:
        print("Beendet.")


if __name__ == "__main__":
    main()
