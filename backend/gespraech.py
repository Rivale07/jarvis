"""Gespraech (6k aus main.py): eine oder mehrere Runden hintereinander (zuhoeren, erkennen, antworten,
Folgefrage), die Ausloeser (Wake Word, Taste, Fenster), Pausieren, die Verbindung zum Fenster,
der Mikro Waechter und Meldungen des Gedaechtnisses, die Jarvis von sich aus sagt."""

import asyncio
import json
import threading
import time

from backend import ablauf, antworten, audio, config, einstellungen, fenster, hoeren, protokoll, stt, tray
from backend.antworten import abschnitt
from backend.brain.wahl import von_hand, waehlen
from backend.fenster import aufgabe, ereignis, senden, zustand
from backend.hoeren import ist_stoppwort

_belegt = asyncio.Lock()     # immer nur ein Gespraech gleichzeitig
_pausiert = False            # Zuhoeren pausiert (Tray Menue, "Mikro stumm" in der App): kein Wake Word, kein Reden, keine Taste
_stopp_aufnahme = threading.Event()   # 9a: Stopp (Esc, Klick) oder Pausieren beendet eine laufende Aufnahme

async def _gespraech(text: str | None = None, meldung: bool = False, leise: bool = False,
                     modell: str = "auto") -> None:
    """Ein Gespraech: eine oder mehrere Runden hintereinander.

    Ohne text wird zuerst zugehoert, mit text (getippt) direkt gefragt.
    meldung: text ist keine Frage von Oliver, sondern eine Meldung an Claude (z. B. Rueckfrage vom
    Gedaechtnis). Claude sagt sie in eigenen Worten, danach ist das Folgefragen Fenster offen.
    leise (9a, nur getippt): Antwort nur als Text, keine Stimme, kein Folgefragen Fenster danach.
    modell (9a, nur getippt): "auto" (normale Wahl), "haiku", "sonnet" oder "opus" (Modellwahl der App).
    """
    async with _belegt:
        pcm, marken, folge, nach_unterbrechung = None, {}, False, False
        fortsetzung_von: str | None = None    # erster Teil einer Frage, an der Oliver weitergeredet hat
        getippt = text is not None and not meldung
        _stopp_aufnahme.clear()
        if getippt:
            protokoll.neue_frage()
            protokoll.eintrag("Code", f"Getippt{' (leise)' if leise else ''}"
                                      f"{', Modell ' + modell if modell != 'auto' else ''}: {text}")
        try:
            while True:
                if _pausiert and text is None:     # getippt geht auch pausiert, Zuhoeren nicht
                    break
                if text is None:
                    if pcm is None:
                        if folge:
                            await zustand("folgefrage", "Antwort fertig, Folgefragen Fenster",
                                           sekunden=config.FOLGEFRAGE_S)
                        else:
                            await zustand("hoert", "nach Unterbrechen" if nach_unterbrechung else "Gespräch beginnt")
                        warten = config.FOLGEFRAGE_S if folge else config.WARTEN_AUF_SPRACHE_S
                        vorlauf = 0.0 if folge else _vorlauf_holen()
                        mindest = config.FOLGEFRAGE_AB_S if folge else 0.1
                        try:
                            pcm = await asyncio.to_thread(hoeren.aufnehmen_wach, warten, mindest, _stopp_aufnahme,
                                                          None, vorlauf)
                        except audio.MikroFehler as fehler:
                            await _kein_mikro(str(fehler))
                            break
                        marken = {"aufnahme_ende": time.perf_counter(),
                                  "letztes_wort": audio.zeit_letztes_wort}
                        if _stopp_aufnahme.is_set() and not _pausiert:
                            # 9a: Esc oder Klick in der App, waehrend Jarvis zuhoerte: nichts davon wird eine Frage
                            protokoll.eintrag("Ohr", "Aufnahme gestoppt (Esc oder Klick in der App), verworfen")
                            await zustand("wartet", "Stopp in der App", "Okay, still.")
                            await senden("still")
                            return
                        if not pcm or _pausiert:
                            protokoll.eintrag("Ohr", "Folgefragen Fenster zu, nichts gesagt" if folge
                                              else "Nichts gehört")
                            if not folge and not _pausiert:
                                await zustand("wartet", "nichts gehört", "Nichts gehoert.")
                            break
                    await zustand("erkennt", "Oliver hat geredet")
                    roh = None
                    if nach_unterbrechung and len(pcm) <= 1.8 * 2 * config.SAMPLERATE:
                        # Kurz nach dem Unterbrechen ist oft ein Stoppwort gemeint ("Okay, reicht", mit dem
                        # Rand der Aufnahme bis 1,8 s). Der Hinweis gilt nur fuer diese Pruefung: Ist es kein
                        # Stoppwort, wird normal erkannt. Sonst wurde "Hey Jarvis!" mit Hinweis zu
                        # "Fight Jarvis." und ging als Frage an Claude (2026-12-02).
                        mit_hinweis = await asyncio.to_thread(stt.erkennen_mit_hinweis, pcm, config.STOPPWORT_HINWEIS)
                        if ist_stoppwort(mit_hinweis):
                            roh = mit_hinweis
                    if roh is None:
                        roh = await asyncio.to_thread(hoeren.erkennen, pcm)
                    marken["text_fertig"] = time.perf_counter()
                    text = hoeren.ohne_wakeword(roh)
                    # Sprechdauer ohne den Rand, den die Aufnahme vorne und hinten dazugibt
                    dauer_s = len(pcm) / 2 / config.SAMPLERATE - 0.5
                    if text and hoeren.nur_name(roh,nach_unterbrechung, marken.get("letztes_wort"), dauer_s):
                        text = ""
                    w = stt.letzte_werte()
                    werte = (f', Whisper logprob {w.get("logprob")}, Kompression {w.get("kompression")}'
                             if w else "")
                    if not roh.strip():
                        # 6i: Der Sprachfilter hat keine Sprache gefunden (Geraeusch, Atmen), oder ein
                        # Segment wiederholte sich. Vorher erfand Whisper hier Saetze ("Bis zum naechsten Mal.")
                        protokoll.eintrag("Ohr", f'Verworfen, keine Sprache erkannt ({dauer_s:.1f} s'
                                                 f'{", Folgefrage" if folge else ""}{werte}'
                                                 f'{", verworfen: " + repr(w["verworfen_text"]) if w.get("verworfen_text") else ""})')
                        await ereignis("verworfen", "Geräusch, keine Sprache erkannt")
                    else:
                        protokoll.eintrag("Ohr", f'Erkannt ({"Folgefrage, " if folge else ""}'
                                          f'{"nach Unterbrechen, " if nach_unterbrechung else ""}{dauer_s:.1f} s'
                                          f'{werte}): "{roh}"')
                    nach_unterbrechung = False
                    pcm, folge = None, False
                    if fortsetzung_von:
                        # 6h: Oliver hat beim Nachdenken weitergeredet. Beide Teile sind eine Frage.
                        # Im Fenster steht sie als ein Eintrag mit dem ganzen Text (6i).
                        text = f"{fortsetzung_von} {text}".strip() if text else fortsetzung_von
                        await ereignis("fortsetzung", f"Weitergeredet, zusammen gefragt: {text}")
                        fortsetzung_von = None
                        await senden("erkannt", text=text,
                                      sekunden=abschnitt(marken, "aufnahme_ende", "text_fertig"))
                    elif roh.strip():          # Verworfenes erscheint nicht als "(nichts verstanden)"
                        await senden("erkannt", text=roh,
                                      sekunden=abschnitt(marken, "aufnahme_ende", "text_fertig"))
                    if not text:
                        if roh:
                            # Nur "Jarvis" oder "Hey Jarvis" gesagt, auch als Unterbrechung:
                            # keine Frage an Claude, weiter zuhoeren wie nach dem Wake Word.
                            # (Fehler 2026-11-30: text blieb "" statt None, ging so leer an Claude.)
                            text = None
                            _vorlauf_holen()      # alter Vorlauf wuerde nur das Ende von "Jarvis" enthalten
                            await ereignis("nur_jarvis", f'Nur "{roh.strip()}" gehört, höre zu')
                            continue
                        break              # nichts verstanden
                else:
                    marken = {"text_fertig": time.perf_counter()}

                if ist_stoppwort(text):
                    protokoll.eintrag("Ohr", f'Stoppwort "{text}": still, zurück ins Warten')
                    await zustand("wartet", "Stoppwort", "Okay, still.")
                    await senden("still")
                    return

                # Offener Hinweis zu einer abgebrochenen Sonnet-Antwort: dann antwortet Sonnet direkt (6j).
                # 9a: Getipptes mit einem von Hand gewaehlten Modell geht direkt an dieses.
                if getippt and modell != "auto":
                    wahl = von_hand(modell, antworten.sonnet_offen())
                else:
                    wahl = waehlen(antworten.sonnet_offen())
                await ereignis("gehirn", f"{wahl.modell.capitalize()} antwortet ({wahl.grund})")
                ausgang = await antworten.beantworten(text, marken, wahl, eigene_worte=not meldung,
                                                      leise=getippt and leise)
                meldung = False
                if getippt and leise and ausgang == "fertig":
                    # 9a: Getippt heisst leise: kein Folgefragen Zuhoeren danach
                    protokoll.eintrag("Code", "Ausgang: fertig (leise, kein Folgefragen Fenster)")
                    protokoll.neue_frage()
                    break
                getippt = False                # weitere Runden (Folgefrage) sind gesprochen
                if isinstance(ausgang, tuple) and ausgang[0] == "fortsetzung":
                    fortsetzung_von = text     # noch nicht ins Gedaechtnis, erst die ganze Frage
                text = None
                protokoll.eintrag("Code", f"Ausgang: {ausgang[0] if isinstance(ausgang, tuple) else ausgang}")
                if not (isinstance(ausgang, tuple) and ausgang[0] == "fortsetzung"):
                    protokoll.neue_frage()     # was jetzt kommt, ist eine neue Frage
                if ausgang == "still":
                    await zustand("wartet", "Stoppwort oder Ruhe gewünscht", "Okay, still.")
                    await senden("still")
                    return
                if ausgang == "fertig":
                    folge = config.FOLGEFRAGE_S > 0
                    if not folge:
                        break
                elif ausgang == "unterbrochen":
                    folge, nach_unterbrechung = False, True
                elif isinstance(ausgang, tuple):
                    _, pcm, marken = ausgang
                    nach_unterbrechung = True
                else:
                    break
        finally:
            if _pausiert:
                await zustand("pausiert", "Gespräch zu Ende, Zuhören pausiert")
            elif ablauf.jetzt() not in ("wartet", "kein_mikro"):
                await zustand("wartet", "Gespräch zu Ende")


# ---------------------------------------------------------------- Ausloeser

def ausloesen(woher: str) -> None:
    """Wake Word, Taste oder Fenster. Darf aus jedem Faden aufgerufen werden.

    Wartet Jarvis, beginnt ein Gespraech. Antwortet er gerade, wird unterbrochen
    und gleich zugehoert. Hoert er schon zu, passiert nichts.
    """
    fenster.loop.call_soon_threadsafe(_ausloesen_hier, woher)


_vorlauf = 0.0      # Vorlauf fuer die naechste Aufnahme, nach dem Wake Word


def _vorlauf_holen() -> float:
    global _vorlauf
    wert, _vorlauf = _vorlauf, 0.0
    return wert


def _ausloesen_hier(woher: str) -> None:
    global _vorlauf
    if _pausiert:
        return
    if woher == "Wake Word":
        hoeren.wakeword_zeit = time.perf_counter()     # auch waehrend einer Aufnahme, fuer nur_name
    # Nach dem Wake Word redet man oft ohne Pause weiter. Der Anfang davon
    # lief schon, bevor die Aufnahme startet, darum ein Stueck Vorlauf.
    vorlauf = config.WAKEWORD_VORLAUF_S if woher == "Wake Word" else 0.0
    if not _belegt.locked():
        _vorlauf = vorlauf
        protokoll.neue_frage()
        aufgabe(ereignis("ausloeser", f"{woher}: Gespräch beginnt"))
        aufgabe(_gespraech())
    elif antworten.unterbrechen_jetzt is not None and not ablauf.hoert_gerade():
        _vorlauf = vorlauf
        aufgabe(ereignis("unterbrechen", f"Unterbrochen durch {woher}"))
        antworten.unterbrechen_jetzt()


def pausieren(an: bool) -> None:
    """Zuhoeren pausieren oder fortsetzen. Darf aus jedem Faden aufgerufen werden."""
    fenster.loop.call_soon_threadsafe(_pausieren_hier, an)


def _pausieren_hier(an: bool) -> None:
    global _pausiert
    _pausiert = an
    if an:
        _stopp_aufnahme.set()      # 9a: eine laufende Aufnahme endet sofort ("Mikro stumm hoert wirklich nichts")
    if an and antworten.unterbrechen_jetzt is not None:
        antworten.unterbrechen_jetzt()
    if an or not _belegt.locked():
        aufgabe(zustand("pausiert" if an else "wartet",
                        "Zuhören pausiert" if an else "Zuhören fortgesetzt"))
    aufgabe(senden("pausiert", an=an))


def pausiert() -> bool:
    return _pausiert


def _stoppen_hier() -> None:
    """9a: Esc oder Klick aufs Hologramm, waehrend Jarvis spricht: still, wie ein Stoppwort. Hoert er
    gerade zu, wird die Aufnahme verworfen. Sonst passiert nichts."""
    if antworten.unterbrechen_jetzt is not None and not ablauf.hoert_gerade():
        aufgabe(ereignis("unterbrechen", "Gestoppt in der App"))
        antworten.unterbrechen_jetzt("stopp")
    elif ablauf.hoert_gerade():
        _stopp_aufnahme.set()
        aufgabe(ereignis("unterbrechen", "Zuhören gestoppt in der App"))


async def verbindung(ws) -> None:
    """Ein Fenster hat sich verbunden: Zustand und Mikro schicken, dann seine Nachrichten annehmen."""
    fenster.verbunden.append(ws)
    try:
        await ws.send(json.dumps({"typ": "zustand", "zustand": ablauf.jetzt(),
                                  "text": ablauf.TEXTE[ablauf.jetzt()]}))
        await ws.send(json.dumps({"typ": "status", "text": ablauf.TEXTE[ablauf.jetzt()]}))
        await ws.send(json.dumps({"typ": "mikro", "name": _mikro_jetzt}))
        await ws.send(json.dumps({"typ": "pausiert", "an": _pausiert}))
        async for nachricht in ws:
            try:
                daten = json.loads(nachricht)
            except json.JSONDecodeError:
                continue
            typ = daten.get("typ")
            if typ == "zuhoeren":
                _ausloesen_hier("Fenster")
            elif typ == "text":
                text = str(daten.get("text", "")).strip()
                if text and not _belegt.locked():
                    # 9a: ohne die Angaben wie bisher (laut, Auto), so schickt es auch der Ablauftest
                    modell = str(daten.get("modell") or "auto")
                    aufgabe(_gespraech(text, leise=bool(daten.get("leise")),
                                       modell=modell if modell in config.MODELLWAHL else "auto"))
            elif typ == "pausieren":
                _pausieren_hier(bool(daten.get("an")))
            elif typ == "stopp":
                _stoppen_hier()
            else:
                from backend import app_dienst
                await app_dienst.nachricht(ws, daten)
    finally:
        if ws in fenster.verbunden:
            fenster.verbunden.remove(ws)
        from backend import app_dienst
        app_dienst.getrennt(ws)


# ---------------------------------------------------------------- Mikro

async def _kein_mikro(grund: str) -> None:
    """Zeigt im Fenster und im Tray, dass kein Mikro da ist."""
    if ablauf.jetzt() != "kein_mikro":
        print(f"Kein Mikro: {grund}")
        await zustand("kein_mikro", f"kein Mikro ({grund})")
        await ereignis("mikro", f"Kein Mikro ({grund})")


async def mikro_wachen() -> None:
    """Prueft alle paar Sekunden das Mikro. Fehlt es, steht das im Fenster und im Tray.
    Kommt es wieder (Headset nach dem Anmelden bereit), laeuft alles von selbst weiter."""
    global _mikro_jetzt
    while True:
        fehler = await asyncio.to_thread(audio.mikro_pruefen)
        name = audio.mikro_name()
        if name != _mikro_jetzt:
            # Welches Mikro gerade laeuft: im Tray Text und im Fenster, Wechsel als Meldung
            if name and _mikro_jetzt:
                print(f"Mikro gewechselt: {_mikro_jetzt} -> {name}")
                await ereignis("mikro", f"Mikro gewechselt: jetzt {name}")
            elif name:
                print(f"Mikro: {name}")
            _mikro_jetzt = name
            tray.mikro(name or "keins")
            await senden("mikro", name=name)
            if ablauf.jetzt() in ("wartet", "pausiert"):
                tray.zustand(ablauf.jetzt(), ablauf.TEXTE[ablauf.jetzt()])     # Tray Text mit Mikro auffrischen
        if fehler and not _belegt.locked() and not _pausiert:
            await _kein_mikro(fehler)
        elif not fehler and ablauf.jetzt() == "kein_mikro":
            print("Mikro wieder da")
            await ereignis("mikro", "Mikro wieder da")
            await zustand("wartet", "Mikro wieder da")
        await asyncio.sleep(config.MIKRO_PRUEFEN_S)


_mikro_jetzt: str | None = None


# ---------------------------------------------------------------- Meldungen des Gedaechtnisses

_meldungen: asyncio.Queue | None = None


def meldungen_einrichten() -> None:
    """Beim Start (im Hauptfaden): ab jetzt kommen Meldungen des Schreibers an."""
    global _meldungen
    _meldungen = asyncio.Queue()


def meldung_vom_gedaechtnis(art: str, text: str, nr: int) -> None:
    """Vom Schreiber (eigener Faden): eine Rueckfrage oder ein Fehler beim Speichern."""
    if fenster.loop is not None and _meldungen is not None:
        fenster.loop.call_soon_threadsafe(_meldungen.put_nowait, (art, text, nr))


async def meldungen_sagen() -> None:
    """Sagt Meldungen des Schreibers von sich aus, sobald Jarvis gerade nichts tut (nicht spricht,
    nicht zuhoert). Danach ist das Folgefragen Fenster offen, Oliver kann gleich antworten."""
    while True:
        art, text, nr = await _meldungen.get()
        while _belegt.locked() or _pausiert:
            await asyncio.sleep(0.3)
        protokoll.neue_frage()
        protokoll.eintrag("Code", f"Meldung vom Schreiber (zu #{nr:04d}) wird gesagt: {art}: {text}")
        anweisung = (f"[Meldung vom Gedächtnis-Schreiber, keine Nachricht vom Nutzer. Beim Speichern zu einer "
                     f"früheren Äusserung des Nutzers kam: {art}: {text}. Sag ihm das jetzt kurz in deinen eigenen "
                     f"Worten, bei einer Rückfrage frag ihn. Setz dabei kein [MERKEN].]")
        await _gespraech(anweisung, meldung=True)


