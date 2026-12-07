"""Einstieg. Start: python -m backend.main  (Optionen: --autostart)

Jarvis wartet auf einen Ausloeser (Wake Word, Taste, Fenster), fuehrt dann ein
Gespraech: zuhoeren, erkennen, Claude fragen, vorlesen. Danach je nach Ausgang
weiter: Folgefrage, Unterbrechen durch Reden oder zurueck ins Warten.

Alle offenen Fenster bekommen dieselben Nachrichten. Ohne Fenster laeuft
Jarvis trotzdem (z. B. nach dem Autostart).
"""

import asyncio
import json
import re
import sys
import threading
import time
import webbrowser
from contextlib import closing
from pathlib import Path

from websockets.asyncio.server import serve

from backend import ablauf, audio, brain, config, gedaechtnis, persona, protokoll, stt, tray, tts, wakeword
from backend.brain.wahl import ABGABE_GRUND, Wahl, waehlen
from backend.vorlesen import SatzSammler, Vorleser

FENSTER = Path(__file__).resolve().parent.parent / "ui" / "index.html"
PROTOKOLL = Path(__file__).resolve().parent.parent / "data" / "logs" / "zeiten_2.csv"

_loop: asyncio.AbstractEventLoop | None = None
_belegt = asyncio.Lock()     # immer nur ein Gespraech gleichzeitig
_pausiert = False            # Zuhoeren pausiert (Tray Menue): kein Wake Word, kein Reden, keine Taste
_unterbrechen = None         # waehrend einer Antwort: stoppt Claude und Stimme
# Nach einem Unterbrechen: Hintergrund, der unsichtbar mit den naechsten Fragen an Claude geht.
# Eine Liste, damit ein zweites Unterbrechen den ersten Hinweis nicht ueberschreibt
# (Fehler 2026-11-30: der Hinweis zu TCP ging so verloren). Je Eintrag: text, rest (Fragen)
_hinweise: list[dict] = []
_HINWEISE_MAX = 2
_letzte_antwort = ""         # die letzte Antwort, die Jarvis wirklich gesprochen hat (ganze Saetze, 6j)
_fenster = []                # offene Fenster
_aufgaben = set()            # laufende Aufgaben festhalten, sonst raeumt Python sie weg
_suchwoerter: list = []      # fertige Toene fuer "Ich schau kurz nach.", beim Start erzeugt
_such_nr = 0
_werkzeug_ziel = None        # die laufende Antwort will wissen, wenn Claude ein Werkzeug benutzt


def _werkzeug_benutzt(name: str, eingabe: dict) -> None:
    """Vom Gehirn gemeldet (Faden der Antwort), weiter an die laufende Antwort."""
    ziel = _werkzeug_ziel
    if ziel is not None:
        ziel(name, eingabe)

# Nur ganz eindeutige Stoppwoerter, als Abkuerzung (kosten so nichts). Alles andere ("passt schon",
# "lass gut sein", "okay reicht") geht an Haiku, und der erkennt selbst, ob Oliver nur Ruhe will
# (Grundsatz "Bedeutung erkennt die KI", 2026-12-03).
_STOPPWOERTER = {"stopp", "stop", "ruhe", "sei still", "halt"}
# Auch so, wie Whisper "Jarvis" manchmal verhoert ("Hi Chavez" kam mit Olivers Stimme vor)
_NAME = (r"(jarvis|javis|jervis|jarvi|jarwis|tschavis|dscharwis|dscharvis|tscharwis|"
         r"chavez|chaves|chavis|tschavez|scharwis|charvis|tscharvis)")
_WAKEWORD_VORNE = re.compile(rf"^\W*((hey|hei|he|ey|hi)\W+)?{_NAME}\b\W*", re.IGNORECASE)


# ---------------------------------------------------------------- Fenster

async def _senden(typ: str, **daten) -> None:
    """Schickt eine Nachricht an alle offenen Fenster."""
    nachricht = json.dumps({"typ": typ, **daten})
    for ws in list(_fenster):
        try:
            await ws.send(nachricht)
        except Exception:
            pass


async def _zustand_zeigen(zustand: str, text: str, **daten) -> None:
    """Tray und Fenster bekommen den Zustand (immer im Hauptfaden)."""
    tray.zustand(zustand, text)
    await _senden("zustand", zustand=zustand, text=text, **daten)
    await _senden("status", text=text)


async def _zustand(zustand: str, grund: str, text: str | None = None, **daten) -> None:
    """Wechselt den zentralen Zustand (backend/ablauf.py) und zeigt ihn. text ersetzt den
    Standardtext. daten gehen mit ans Fenster (z. B. sekunden beim Zuhoeren auf Folgefragen)."""
    await _zustand_zeigen(zustand, ablauf.wechseln(zustand, grund, text), **daten)


def _zustand_aus_faden(zustand: str, grund: str, text: str | None = None,
                       nur_aus: set[str] | None = None) -> None:
    """Wie _zustand, aus einem anderen Faden (Antwort, Stimme): Der Zustand wechselt sofort, nur das
    Anzeigen geschieht im Hauptfaden. Vorher wechselte auch der Zustand erst dort (6k).
    nur_aus: siehe ablauf.wechseln."""
    text = ablauf.wechseln(zustand, grund, text, nur_aus)
    if text is not None:
        _aus_faden(_zustand_zeigen(zustand, text))


_EREIGNIS_WER = {"ausloeser": "Ohr", "unterbrechen": "Ohr", "ignoriert": "Ohr", "mikro": "Ohr",
                 "nur_jarvis": "Ohr", "verworfen": "Ohr", "fortsetzung": "Code", "gehirn": "Code",
                 "suche": "Gehirn", "ruhe": "Gehirn", "merken": "Gehirn", "gedaechtnis": "Schreiber"}


async def ereignis(art: str, text: str, wer: str | None = None, **daten) -> None:
    """Meldet ein einzelnes Ereignis ans Fenster, z. B. "Wake Word erkannt". Kommt auch ins Ablaufprotokoll.

    Allgemein gehalten: Spaeter kommen hier auch die Ereignisse von Werkzeugen
    an (art "werkzeug"), ohne dass das Fenster umgebaut werden muss.
    wer: fuers Protokoll (z. B. "Haiku"), sonst nach der Art.
    """
    protokoll.eintrag(wer or _EREIGNIS_WER.get(art, "Code"), text)
    await _senden("ereignis", art=art, text=text, zeit=time.strftime("%H:%M:%S"), **daten)


def _aus_faden(coro) -> None:
    """Startet eine Aufgabe im Haupt Faden, aus einem anderen Faden heraus."""
    asyncio.run_coroutine_threadsafe(coro, _loop)


def _aufgabe(coro) -> None:
    aufgabe = asyncio.create_task(coro)
    _aufgaben.add(aufgabe)
    aufgabe.add_done_callback(_aufgaben.discard)


# ---------------------------------------------------------------- Zeiten

def _abschnitt(marken: dict, von: str, bis: str) -> float | None:
    if marken.get(von) is None or marken.get(bis) is None:
        return None
    return round(marken[bis] - marken[von], 2)


def _zeiten_auswerten(marken: dict) -> dict:
    """Macht aus den Zeitpunkten die Abschnitte bis zum ersten Ton."""
    start = "letztes_wort" if marken.get("letztes_wort") else "text_fertig"
    return {
        "pause": _abschnitt(marken, "letztes_wort", "aufnahme_ende"),
        "erkennen": _abschnitt(marken, "aufnahme_ende", "text_fertig"),
        "claude": _abschnitt(marken, "text_fertig", "claude_erstes"),
        "satz": _abschnitt(marken, "claude_erstes", "erster_satz_da"),
        "stimme": _abschnitt(marken, "erster_satz_da", "erster_ton"),
        "gesamt": _abschnitt(marken, start, "erster_ton"),
    }


def _zeiten_speichern(art: str, wahl: Wahl, text: str, abschnitte: dict) -> None:
    """Haengt eine Zeile an data/logs/zeiten_2.csv an, mit Gehirn und Grund der Wahl.
    (zeiten.csv ist die alte Datei ohne diese Spalten.)"""
    datei = PROTOKOLL
    neu = not datei.exists()
    datei.parent.mkdir(parents=True, exist_ok=True)
    with datei.open("a", encoding="utf-8") as f:
        if neu:
            f.write("zeit;art;gehirn;grund;" + ";".join(abschnitte) + ";text\n")
        werte = ";".join("" if w is None else f"{w:.2f}" for w in abschnitte.values())
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')};{art};{wahl.modell};{wahl.grund};"
                f"{werte};{text.replace(';', ',')}\n")


# ---------------------------------------------------------------- Text pruefen

def _ohne_wakeword(text: str) -> str:
    """Nimmt ein "Hey Jarvis" am Anfang weg. Kommt vor, wenn es mit aufgenommen wurde."""
    return _WAKEWORD_VORNE.sub("", text).strip()


_wakeword_zeit = -100.0      # wann das Wake Word zuletzt angeschlagen hat (perf_counter)
_NUR_GRUSS_UND_WORT = re.compile(r"^\W*(hey|hei|he|ey|hi)\W+[\w-]+\W*$", re.IGNORECASE)


_NAME_GANZ = re.compile(rf"^{_NAME}$")
_RUFEN = {"hey", "hei", "he", "ey", "hi", "hai", "hallo", "hello", "na", "jo", "yo", "du"}


def _nur_name(roh: str, nach_unterbrechung: bool, letztes_wort: float | None, dauer_s: float) -> bool:
    """True, wenn nur "Hey Jarvis" gesagt wurde, auch wenn Whisper den Namen falsch erkennt
    ("Hey, Chavez!", "Hei, Charles.", "Let's have this."). Jede Verwechslung einzeln
    aufzulisten, geht nie ganz auf.

    1. Whisper hat einen Namen erkannt: Dann zaehlt der Text. Nur Name, hoechstens mit einem
       ganz kurzen Wort dabei ("Hey", "Hi", "Fai Chavez"). "Wie spaet ist es, Jarvis?" und
       "Danke, Jarvis." sind echte Saetze (Falle vom 2026-11-30: der Satz endet mit dem Namen,
       das Wake Word schlaegt also am Ende an).
    2. Whisper hat keinen Namen erkannt: Das Wake Word hat genau am Ende einer kurzen Aeusserung
       (hoechstens 1,5 s, hoechstens 3 Woerter) angeschlagen. Dann war es der Name, falsch verstanden.
    3. Oder: Text ist nur "Hey" plus ein Wort, und eben wurde unterbrochen oder das Wake Word kam.
    """
    if ist_stoppwort(roh):
        return False
    woerter = re.findall(r"[\wäöüÄÖÜß'-]+", roh.lower())
    if not woerter:
        return False
    namen = [w for w in woerter if _NAME_GANZ.match(w)]
    if namen:
        # Rufen zaehlt nicht als Inhalt ("Charvis, hallo? Charvis?" kam so vor)
        rest = [w for w in woerter if w not in namen and w not in _RUFEN]
        # Ein kurzes Wort davor ist meist ein verhoertes "Hey" ("Fai", "Vai", "Bye", 6i: "Faye").
        # "Danke, Jarvis" (5 Buchstaben) bleibt ein echter Satz. 6j: Nur VOR dem Namen, denn danach ist es
        # die Frage ("Jarvis, News?", "Jarvis, Zeit?" wurden sonst als blosses "Hey Jarvis" verschluckt).
        if not rest:
            return True
        vor_dem_namen = woerter.index(rest[0]) < woerter.index(namen[0])
        return len(rest) == 1 and len(rest[0]) <= 4 and vor_dem_namen
    if (letztes_wort is not None and letztes_wort - 0.3 <= _wakeword_zeit <= letztes_wort + 1.5
            and dauer_s <= 1.5 and len(woerter) <= 3):
        return True
    eben = nach_unterbrechung or time.perf_counter() - _wakeword_zeit < 4
    return eben and bool(_NUR_GRUSS_UND_WORT.match(roh))


# ---------------------------------------------------------------- Satzende

_vorerkannt: tuple[bytes, str] | None = None     # (Aufnahme, Text) vom probeweisen Erkennen


def klingt_fertig(text: str) -> bool:
    """Klingt der erkannte Text wie ein fertiger Satz? Fuer das schlauere Ende vom Reden.

    ".", "?" oder "!" am Ende: fertig, ausser das letzte Wort laesst den Satz offen ("und",
    "dass", "von"). Whisper setzt auch hinter halbe Saetze Satzzeichen, sogar "?"
    ("Okay, kannst du mir starten?"). Ohne Satzzeichen, mit "..." oder Komma: offen.
    """
    t = text.strip()
    if not t or t.endswith(("...", "…", ",", "-", ":", ";")):
        return False
    if t[-1] not in ".?!":
        return False
    woerter = re.findall(r"[\wäöüÄÖÜß]+", t.lower())
    return bool(woerter) and woerter[-1] not in config.SATZENDE_OFFEN


def _probe_erkennen(pcm: bytes) -> bool:
    """Wird nach der kurzen Pause aufgerufen: probeweise erkennen und merken.
    Ist der Satz fertig, endet die Aufnahme und der Text wird gleich weiterverwendet."""
    global _vorerkannt
    text, sicherheit = stt.erkennen_probe(pcm)
    _vorerkannt = (pcm, text)
    if sicherheit < config.SATZENDE_SICHERHEIT:
        return False       # letztes Wort vermutlich erfunden, weil der Satz abbricht
    return klingt_fertig(_ohne_wakeword(text) or text)


def _satzende():
    if not config.SATZENDE_SCHLAU:
        return None
    return (config.SATZENDE_KURZ_S, config.SATZENDE_LANG_S, _probe_erkennen)


def _erkennen(pcm: bytes) -> str:
    """Wie stt.erkennen, nimmt aber das probeweise Erkannte, wenn es genau diese Aufnahme war."""
    if _vorerkannt is not None and _vorerkannt[0] == pcm:
        return _vorerkannt[1]
    return stt.erkennen(pcm)


def ist_stoppwort(text: str) -> bool:
    """True, wenn nur ein ganz eindeutiges Stoppwort gesagt wurde ("Stopp", "Ruhe", "Sei still", "Halt").
    Wiederholt ("Stopp, stopp") und mit "Jarvis" davor oder danach zaehlt auch. Alles andere
    entscheidet Haiku (Zeichen [RUHE])."""
    einfach = " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())
    einfach = re.sub(rf"\b(hey )?{_NAME}\b", " ", einfach)
    einfach = " ".join(einfach.replace("sei still", "sei_still").split())
    woerter = [w.replace("_", " ") for w in einfach.split()]
    return bool(woerter) and all(w in _STOPPWOERTER for w in woerter)


def _hinweis_text(frage: str, gesprochen: list[str], angefangen: str | None, ungehoert: str,
                  gehirn: str = "") -> str:
    """Hintergrund fuer Claude: was von einer abgebrochenen Antwort gehoert wurde und was nicht.

    Claude hat die Antwort oft schon viel weiter geschrieben, als vorgelesen wurde, und
    alles steht im Verlauf. Darum nennt der Hinweis ausdruecklich die Stelle, ab der nichts
    mehr gehoert wurde. Nur "gehoert wurde X" reichte nicht: Haiku hielt dann das Ende des
    geschriebenen Textes fuer die Stelle, wo es war (Test 2026-11-30, "Bei Fast Retransmit").
    Bewusst als Hintergrund formuliert, nicht als Auftrag: Ein Hinweis, der wie eine Aufgabe
    klingt, fuehrte zu "Wo ich stehen geblieben bin: ..." und Angeboten weiterzumachen.
    """
    # gehirn: seit 6j steht hier nichts mehr zur Abgabe. Solange ein Hinweis zu einer Sonnet-Antwort
    # offen ist, antwortet Sonnet direkt (brain/wahl.py), Haiku sieht ihn nie.
    teile = [f'[Hintergrund zu deiner Antwort auf "{frage}": Sie wurde beim Vorlesen abgebrochen.']
    if gesprochen:
        teile.append(f'Der Nutzer hat nur diesen Anfang gehört: "{" ".join(gesprochen)}"')
    if angefangen:
        teile.append(f'Mitten in diesem Satz wurde abgebrochen: "{angefangen}"')
    if not gesprochen and not angefangen:
        teile.append("Der Nutzer hat davon nichts gehört.")
    if ungehoert:
        kurz = ungehoert if len(ungehoert) <= 160 else ungehoert[:160].rsplit(" ", 1)[0] + " ..."
        teile.append(f'Nicht gehört hat er alles ab hier: "{kurz}" Das und alles danach gilt als nie gesagt.')
    else:
        teile.append("Alles danach gilt als nie gesagt.")
    stelle = angefangen or (gesprochen[-1] if gesprochen else None)
    if stelle:
        teile.append(f'Du warst also erst bei: "{stelle}"')
    # Kleinkram 6h: "Wo warst du stehen geblieben?" nannte manchmal Begriffe aus dem nicht gehoerten
    # Teil ("der Dreiwege-Handschlag kam bei dir nicht mehr an"). Auch das gilt als sagen.
    teile.append("Den nicht gehörten Teil erwähnst du in keiner Form, auch nicht als Vorschau, als "
                 "'kam nicht mehr an' oder als Aufzählung, was noch gefolgt wäre. Will er, dass du weitermachst, "
                 "mach genau dort weiter. Geht seine Nachricht um etwas anderes, ignoriere diesen Hintergrund. "
                 "Sprich nie über diesen Hintergrund selbst.]")
    return " ".join(teile)


_MERKEN_MUSTER = re.compile("|".join(re.escape(z) for z in (config.MERKEN_ANTWORT_ZEICHEN, config.MERKEN_ZEICHEN)),
                            re.IGNORECASE)


def merken_raus(text: str, gesehen: threading.Event,
                bezug: threading.Event | None = None) -> tuple[str, str]:
    """Nimmt die unsichtbaren Zeichen [MERKEN] und [MERKEN ANTWORT] aus dem Text (nie gesprochen, nie
    angezeigt) und setzt gesehen, bei [MERKEN ANTWORT] zusaetzlich bezug (6j: Oliver meint, was Jarvis
    gerade gesagt hat). Gibt (sauberer Text, angefangenes Zeichen am Ende) zurueck: "[MER" am Ende
    bleibt zurueck, bis das naechste Stueck zeigt, ob es ein Zeichen wird."""
    def weg(treffer: re.Match) -> str:
        gesehen.set()
        if bezug is not None and treffer.group(0).upper() == config.MERKEN_ANTWORT_ZEICHEN:
            bezug.set()
        return ""
    text = _MERKEN_MUSTER.sub(weg, text)
    i = text.rfind("[")
    if i >= 0 and any(z.startswith(text[i:].upper())
                      for z in (config.MERKEN_ZEICHEN, config.MERKEN_ANTWORT_ZEICHEN)):
        return text[:i], text[i:]
    return text, ""


def _unterbrochen_merken(vorleser: Vorleser, frage: str, ungehoert: str, wahl: Wahl) -> None:
    """Merkt sich fuer die naechsten Fragen, was von der Antwort wirklich zu hoeren war.

    Der Hinweis geht bei UNTERBRECHEN_HINWEIS_FRAGEN Fragen mit: Test 2026-11-23 zeigte,
    dass Claude ihn eine Frage spaeter schon nicht mehr beachtet. Ob Oliver "weiter" meint,
    erkennt Haiku selbst (6h, vorher Muster). Der Hinweis sagt dazu, welches Gehirn
    unterbrochen wurde, dann gibt Haiku eine Fortsetzung von Sonnet an Sonnet ab.
    """
    global _hinweise
    hinweis = {"text": _hinweis_text(frage, vorleser.gesprochen, vorleser.angefangen, ungehoert, wahl.gehirn),
               "rest": config.UNTERBRECHEN_HINWEIS_FRAGEN, "gehirn": wahl.gehirn}
    _hinweise = (_hinweise + [hinweis])[-_HINWEISE_MAX:]


# ---------------------------------------------------------------- Hoeren

def _wecken_beim_reden(stopp: threading.Event) -> None:
    """Wartet, bis das Reden beginnt, und haelt dann die Erkennung wach.
    Endet, sobald die Aufnahme vorbei ist. Ohne Reden passiert nichts."""
    while not stopp.is_set():
        if audio.sprache_begonnen.wait(0.05):
            stt.wach_halten(stopp)
            return


def _aufnehmen_wach(warten_s: float | None, mindest_s: float = 0.1,
                    stopp: threading.Event | None = None, bei_beginn=None, vorlauf_s: float = 0.0,
                    bei_laenge=None) -> bytes:
    """Aufnehmen wie audio.aufnehmen_wenn_gesprochen, und dabei die Grafikkarte wach halten.
    Mit dem schlaueren Satzende, wenn es eingeschaltet ist."""
    fertig = threading.Event()
    threading.Thread(target=_wecken_beim_reden, args=(fertig,), daemon=True).start()
    try:
        return audio.aufnehmen_wenn_gesprochen(warten_s, mindest_s, stopp, bei_beginn, vorlauf_s, bei_laenge,
                                               _satzende())
    finally:
        fertig.set()


# ---------------------------------------------------------------- Antworten

async def _antworten(text: str, marken: dict, wahl: Wahl, eigene_worte: bool = True):
    """Fragt das gewaehlte Gehirn, zeigt die Antwort Stueck fuer Stueck und liest sie Satz fuer Satz vor.

    Gibt zurueck, wie es ausging:
      "fertig"          ganz vorgelesen
      "unterbrochen"    durch Wake Word, Taste oder Fenster unterbrochen
      ("reden", pcm)    durch Reden unterbrochen, pcm ist das Gesagte
      "fehler"
    """
    global _hinweise, _unterbrechen
    global _werkzeug_ziel, _letzte_antwort
    loop = asyncio.get_running_loop()
    stuecke: asyncio.Queue = asyncio.Queue()
    sucht = threading.Event()        # Claude sucht gerade im Netz, seither kam kein Text
    suchen: list[str] = []           # Suchbegriffe (und gelesene Seiten) dieser Antwort

    def erster_ton():
        if not sucht.is_set():
            _zustand_aus_faden("spricht", "erster Ton", nur_aus={"denkt"})

    vorleser = Vorleser(bei_erstem_ton=erster_ton)
    sammler = SatzSammler()
    gegeben: list[str] = []          # alle Saetze, die an den Vorleser gingen
    abbruch = ablauf.Abbruch(protokoll.nummer())   # ob und warum die Antwort abgebrochen wurde (6k)
    ruhe = threading.Event()         # Claude hat [RUHE] geschrieben
    merken = threading.Event()       # Claude hat [MERKEN] gesetzt: der Schreiber soll laufen
    bezug = threading.Event()        # [MERKEN ANTWORT]: Oliver meint, was Jarvis gerade gesagt hat (6j)
    vorige = _letzte_antwort         # was Jarvis vor dieser Frage zuletzt wirklich gesprochen hat
    mit = list(_hinweise)
    # Hinweise gehen unsichtbar mit, das Fenster zeigt nur die Frage
    # Die Gedaechtnis Uebersicht geht bei jeder Frage mit, damit Claude weiss, wann er nachschauen soll
    frage = "\n".join([h["text"] for h in mit] + [k for k in (gedaechtnis.kontext(),) if k] + [text])
    for h in mit:
        kurz = h["text"] if len(h["text"]) <= 220 else h["text"][:220] + " …"
        protokoll.eintrag("Code", f"Hinweis mitgeschickt (noch {h['rest']} Fragen): {kurz}")
    for h in _hinweise:
        h["rest"] -= 1
    _hinweise = [h for h in _hinweise if h["rest"] > 0]

    def unterbrechen(grund: str = "ausloeser"):
        """Antwort abbrechen: Claude stoppt (lesen), die Stimme sofort. grund siehe ablauf.Abbruch."""
        abbruch.setzen(grund)
        vorleser.abbrechen()

    # Unterbrechen durch Reden: hoert waehrend der ganzen Antwort mit
    lauschen_ende = threading.Event()

    def reden_beginnt():
        # Zuerst der Zustand: ab jetzt nimmt Jarvis auf, ein Ausloeser unterbricht nichts mehr
        _zustand_aus_faden("hoert", "Oliver redet (unterbricht die Antwort)")
        unterbrechen("reden")
        _aus_faden(ereignis("unterbrechen", "Unterbrochen durch Reden"))

    def lauschen() -> bytes:
        """Hoert waehrend der Antwort mit.

        Langes Reden (ab UNTERBRECHEN_AB_S) macht sofort still und ist die neue Frage.
        Kurzes ("Stopp", aber auch Husten) wird erst angehoert: nur ein Stoppwort
        macht still, alles andere wird ignoriert.
        """
        def beginnt():
            # Redet Oliver, bevor Jarvis den ersten echten Satz sagt, faengt Jarvis nicht an (6h).
            # Wird es lang, ist es die Fortsetzung der Frage, sonst geht es danach normal weiter.
            if vorleser.erster_ton is None:
                vorleser.halten.set()

        try:
            while not lauschen_ende.is_set():
                try:
                    pcm = _aufnehmen_wach(None, config.STOPPWORT_AB_S, lauschen_ende, beginnt, 0.0,
                                          (config.UNTERBRECHEN_AB_S, reden_beginnt))
                except audio.MikroFehler:
                    # Mikro kurz weg (Headset ab und an): weiter versuchen, bis es wieder da ist.
                    # Vorher hoerte Jarvis bis zum Ende der Antwort nicht mehr mit (Olivers Test 6e).
                    lauschen_ende.wait(config.MIKRO_NEU_VERSUCH_S)
                    continue
                if not pcm or abbruch.wegen("reden"):
                    return pcm
                kurz = stt.erkennen_mit_hinweis(pcm, config.STOPPWORT_HINWEIS)
                if ist_stoppwort(kurz):
                    unterbrechen("stoppwort")
                    _aus_faden(ereignis("unterbrechen", f'Stoppwort "{kurz}"'))
                    return b""
                vorleser.halten.clear()        # nur ein Geraeusch: Jarvis darf jetzt reden
                _aus_faden(ereignis("ignoriert", f'Kurz gehört und ignoriert: "{kurz}"'))
            return b""
        finally:
            vorleser.halten.clear()

    lauscher = None
    if config.UNTERBRECHEN_DURCH_REDEN:
        lauscher = asyncio.create_task(asyncio.to_thread(lauschen))

    def werkzeug(name: str, eingabe: dict):
        """Claude benutzt ein Werkzeug (im Faden, der die Antwort liest)."""
        lange = name in ("WebSearch", "WebFetch")       # nur dort gibt es notfalls den festen Satz
        if name == "WebSearch":
            text = f"Sucht im Netz: {eingabe.get('query', '')}"
        elif name == "WebFetch":
            from urllib.parse import urlparse
            text = f"Liest im Netz: {urlparse(str(eingabe.get('url', ''))).netloc or eingabe.get('url', '')}"
        elif name == "mcp__jarvis__wetter":
            text = f"Fragt das Wetter ab: {eingabe.get('ort') or config.WETTER_ORT}"
        elif name in ("Read", "Grep", "Glob"):
            ziel = eingabe.get("file_path") or eingabe.get("pattern") or eingabe.get("path") or ""
            text = f"Schaut im Gedächtnis nach: {Path(str(ziel)).name or ziel}"
            # Im Protokoll alles, was er wollte (Pfad und Muster), damit Ablehnungen nachvollziehbar sind
            protokoll.eintrag(wahl.modell.capitalize(), f"{name} {json.dumps(eingabe, ensure_ascii=False)}")
        else:
            text = f"Werkzeug: {name}"
        suchen.append(text)
        marken.setdefault("suche_start", time.perf_counter())
        # Was Claude vor der Suche geschrieben hat ("Das muss ich nachschlagen."), gleich vorlesen.
        # Ohne Leerzeichen nach dem Punkt blieb es sonst bis nach der Suche liegen (Test 2026-12-01: 9 s still).
        for satz in sammler.dazu(" "):
            gegeben.append(satz)
            vorleser.satz(satz)
        loop.call_soon_threadsafe(stuecke.put_nowait, ("stueck", " "))
        sucht.set()
        _zustand_aus_faden("sucht", f"Werkzeug {name}", text, nur_aus={"denkt", "spricht", "sucht"})
        _aus_faden(ereignis("suche", text, wer=wahl.modell.capitalize()))
        if name == "WebFetch":
            protokoll.eintrag(wahl.modell.capitalize(), f"Seite: {eingabe.get('url', '')}")
        # Claude sagt selbst an, was er macht (Systemprompt). Hat er vor dem ersten langen Werkzeug
        # nichts geschrieben, kommt als Notloesung der feste Satz ("Ich schau kurz nach.").
        if lange and "ansage" not in marken:
            marken["ansage"] = bool(gegeben)
            if not gegeben and _suchwoerter:
                threading.Timer(config.SUCHE_NOTSATZ_AB_S, suche_notsatz).start()

    def suche_notsatz():
        """Sucht er immer noch und kam seither nichts, sagt er kurz etwas ("Ich schau kurz nach.")."""
        global _such_nr
        if sucht.is_set() and not abbruch.ist():
            _such_nr = (_such_nr + 1) % len(_suchwoerter)
            vorleser.einschub(*_suchwoerter[_such_nr], config.SUCHE_WOERTER[_such_nr])
            marken["suche_notsatz"] = time.perf_counter()

    def verarbeiten(stueck):
        if sucht.is_set():
            # Suche vorbei, Claude schreibt wieder
            sucht.clear()
            marken["nach_werkzeug"] = time.perf_counter()
            _zustand_aus_faden("spricht" if vorleser.erster_ton else "denkt", "Werkzeug fertig, Claude schreibt",
                               nur_aus={"sucht"})
        if "claude_erstes" not in marken:
            marken["claude_erstes"] = time.perf_counter()
        for satz in sammler.dazu(stueck):
            gegeben.append(satz)
            vorleser.satz(satz)
        loop.call_soon_threadsafe(stuecke.put_nowait, ("stueck", stueck))

    def lesen(antwort, darf_abgeben: bool) -> str | None:
        """Liest eine Antwort und gibt sie weiter. Gibt "abgabe" oder "ruhe" zurueck, wenn das
        Gehirn statt einer Antwort ein Zeichen geschrieben hat, sonst None.

        Der Anfang bleibt zurueck, bis klar ist, ob er ein Zeichen ist. So hoert Oliver bei einer
        Abgabe nichts von Haiku und bei [RUHE] gar nichts. Was die Zeichen bedeuten, entscheidet
        Claude (Systemprompt), der Code erkennt nur das Zeichen."""
        zeichen = {config.RUHE_ZEICHEN: "ruhe"}
        if darf_abgeben:
            zeichen[config.ABGABE_ZEICHEN] = "abgabe"
        wer = wahl.modell.capitalize()
        roh, offen, angefangen, geschrieben = "", True, "", []

        def weiter(text: str) -> None:
            if text:
                geschrieben.append(text)
                verarbeiten(text)

        ergebnis = None
        with closing(antwort):
            for stueck in antwort:
                if abbruch.ist():
                    break             # closing stoppt dabei auch Claude
                if offen:
                    # Anfang zurueckhalten, bis klar ist, ob er ein Zeichen ist
                    roh += stueck
                    sauber, angefangen = merken_raus(roh, merken, bezug)
                    kopf = sauber.lstrip()
                    treffer = next((art for z, art in zeichen.items()
                                    if kopf.upper().startswith(z) or kopf.upper().startswith(z.strip("[]"))), None)
                    if treffer:
                        ergebnis = treffer
                        break         # closing bricht den Rest ab
                    if not kopf or any(z.startswith(kopf.upper()) for z in zeichen):
                        continue      # koennte noch ein Zeichen werden
                    offen = False
                    weiter(sauber)
                    continue
                sauber, angefangen = merken_raus(angefangen + stueck, merken, bezug)
                weiter(sauber)
        if not ergebnis:
            if offen:
                sauber, angefangen = merken_raus(roh, merken, bezug)
                weiter(sauber)
            weiter(angefangen)        # ein angefangenes "[" am Ende war doch kein Zeichen
        if geschrieben:
            protokoll.eintrag(wer, f'Schrieb: "{"".join(geschrieben).strip()}"')
        if ergebnis:
            protokoll.eintrag(wer, {"abgabe": "[ABGABE] gibt an Sonnet ab",
                                    "ruhe": "[RUHE] Nutzer will nur Ruhe"}[ergebnis])
        if abbruch.ist():
            protokoll.eintrag(wer, "Antwort abgebrochen (unterbrochen)")
        return ergebnis

    def abgeben():
        """Haiku gibt ab: ab jetzt antwortet Sonnet, in derselben Antwort."""
        marken["abgabe"] = time.perf_counter()
        wahl.gehirn, wahl.grund, wahl.darf_abgeben = "stark", ABGABE_GRUND, False
        print(f"Gehirn: Haiku gibt an {wahl.modell.capitalize()} ab")
        _zustand_aus_faden("denkt", "Haiku gibt an Sonnet ab", f"Denkt gründlich ({wahl.modell.capitalize()}) ...",
                           nur_aus={"denkt"})
        _aus_faden(_senden("antwort_gehirn", gehirn=wahl.modell.capitalize(), grund=wahl.grund))
        _aus_faden(ereignis("gehirn", f"Haiku gibt an {wahl.modell.capitalize()} ab"))

    def arbeiten():
        # Das Gehirn liefert blockierend, darum in einem eigenen Faden.
        # Saetze gehen direkt von hier an den Vorleser, ohne Umweg.
        try:
            # Ist eine abgebrochene Sonnet-Antwort offen, antwortet Sonnet direkt (wahl.py, 6j). Der
            # Zusatz im Vorspann aus 6i ("antworte nur mit [ABGABE]") ist darum weg.
            erste = f"{config.ABGABE_VORSPANN}\n{frage}" if wahl.darf_abgeben else frage
            art = lesen(brain.fragen(erste, wahl.modell), wahl.darf_abgeben)
            if art == "abgabe" and not abbruch.ist():
                abgeben()
                art = lesen(brain.fragen(config.ABGABE_NACHRICHT, wahl.modell), False)
            if art == "ruhe":
                ruhe.set()            # Oliver will nur Ruhe: nichts sagen, zurueck ins Warten
            if not abbruch.ist():
                for satz in sammler.rest():
                    gegeben.append(satz)
                    vorleser.satz(satz)
            loop.call_soon_threadsafe(stuecke.put_nowait, ("ende", None))
        except Exception as fehler:
            protokoll.eintrag("Code", f"FEHLER beim Gehirn: {fehler}")
            loop.call_soon_threadsafe(stuecke.put_nowait, ("fehler", str(fehler)))
        finally:
            vorleser.ende()

    _unterbrechen = unterbrechen
    _werkzeug_ziel = werkzeug
    fehler = False
    try:
        if wahl.gehirn == "stark":
            await _zustand("denkt", f"Frage an {wahl.modell.capitalize()}",
                           f"Denkt gründlich ({wahl.modell.capitalize()}) ...")
        else:
            await _zustand("denkt", f"Frage an {wahl.modell.capitalize()}")
        await _senden("antwort_start", gehirn=wahl.modell.capitalize(), grund=wahl.grund)
        faden = asyncio.create_task(asyncio.to_thread(arbeiten))
        erstes = True
        while True:
            art, inhalt = await stuecke.get()
            if art == "stueck":
                if erstes:
                    erstes = False
                    await _senden("antwort_zeit",
                                  sekunden=_abschnitt(marken, "text_fertig", "claude_erstes"))
                await _senden("antwort_stueck", text=inhalt)
            elif art == "ende":
                break
            else:
                fehler = True
                await _senden("fehler", text=inhalt)
                break
        await faden
        await asyncio.to_thread(vorleser.warten)
    finally:
        _unterbrechen = None
        _werkzeug_ziel = None
        sucht.clear()
        if not abbruch.wegen("reden"):
            lauschen_ende.set()
        pcm = await lauscher if lauscher else b""
        # Nur ganz gesprochene Saetze zaehlen als gesagt, fuer "Merk dir das" bei der naechsten Frage (6j)
        if vorleser.gesprochen:
            _letzte_antwort = " ".join(vorleser.gesprochen)

    def schreiber_geben() -> None:
        """Olivers Worte an das Gedaechtnis. Bei [MERKEN ANTWORT] dazu, was Jarvis davor gesagt hat."""
        if eigene_worte:
            gedaechtnis.gehoert(text, merken.is_set(), vorige if bezug.is_set() else None)

    if ruhe.is_set() and not pcm:
        await _senden("antwort_verwerfen", frage_auch=False)     # keine leere Antwort im Fenster stehen lassen
        await ereignis("ruhe", "Ruhe gewünscht, Jarvis sagt nichts", wer=wahl.modell.capitalize())
        schreiber_geben()
        return "still"
    if abbruch.ist() or pcm:
        gehoert = " ".join(vorleser.gesprochen
                           + ([vorleser.angefangen + " ..."] if vorleser.angefangen else []))
        marken_reden = {"aufnahme_ende": time.perf_counter(), "letztes_wort": audio.zeit_letztes_wort}
        if pcm and not gehoert:
            # 6h: Weitergeredet, bevor Jarvis etwas gesagt hat.
            # Das ist keine neue Frage, sondern die Fortsetzung: beide Teile werden zu einer Frage.
            # Im Fenster verschwinden der erste Teil und die leere Antwort, die ganze Frage kommt gleich (6i).
            protokoll.eintrag("Code", "Weitergeredet, bevor Jarvis etwas gesagt hat: wird mit dem Rest eine Frage")
            await _senden("antwort_verwerfen", frage_auch=True)
            return ("fortsetzung", pcm, marken_reden)
        await _senden("antwort_unterbrochen", text=gehoert)
        # Was Claude geschrieben hat, aber nie zu hoeren war: ab dem ersten nicht gesprochenen Satz
        ab = len(vorleser.gesprochen) + (1 if vorleser.angefangen else 0)
        ungehoert = " ".join(gegeben[ab:] + [sammler.puffer.strip()]).strip()
        if ungehoert:
            protokoll.eintrag("Stimme", f'Nicht gesprochen: "{ungehoert}"', vorleser.nr)
        _unterbrochen_merken(vorleser, text, ungehoert, wahl)
        schreiber_geben()
        if abbruch.wegen("stoppwort"):
            return "still"
        if pcm:
            return ("reden", pcm, marken_reden)
        await _zustand("unterbrochen", "Wake Word, Taste oder Fenster")
        return "unterbrochen"
    schreiber_geben()
    if fehler:
        return "fehler"

    if len(" ".join(gegeben)) >= config.HINWEIS_WEG_AB_ZEICHEN:
        # Eine lange, ganz gehoerte Antwort (z. B. die Fortsetzung): alte Hinweise zum Abbrechen stimmen nicht mehr
        _hinweise = []
    marken["erster_satz_da"] = vorleser.erster_satz_da
    marken["erster_ton"] = vorleser.erster_ton
    abschnitte = _zeiten_auswerten(marken)
    start = "letztes_wort" if marken.get("letztes_wort") else "text_fertig"
    await _senden("zeiten", **abschnitte, suchen=suchen, ansage=marken.get("ansage"),
                  notsatz="suche_notsatz" in marken,
                  nach_werkzeug=_abschnitt(marken, start, "nach_werkzeug"),
                  abgabe=_abschnitt(marken, start, "abgabe"))
    art = "gesprochen" if marken.get("letztes_wort") else "getippt"
    _zeiten_speichern(art + (f" mit {len(suchen)} Suche(n)" if suchen else ""), wahl, text, abschnitte)
    return "fertig"


# ---------------------------------------------------------------- Gespraech

async def _gespraech(text: str | None = None, meldung: bool = False) -> None:
    """Ein Gespraech: eine oder mehrere Runden hintereinander.

    Ohne text wird zuerst zugehoert, mit text (getippt) direkt gefragt.
    meldung: text ist keine Frage von Oliver, sondern eine Meldung an Claude (z. B. Rueckfrage vom
    Gedaechtnis). Claude sagt sie in eigenen Worten, danach ist das Folgefragen Fenster offen.
    """
    async with _belegt:
        pcm, marken, folge, nach_unterbrechung = None, {}, False, False
        als_folge = False          # die aktuelle Frage kam im Folgefragen Fenster
        letzte_wahl: Wahl | None = None
        fortsetzung_von: str | None = None    # erster Teil einer Frage, an der Oliver weitergeredet hat
        if text is not None and not meldung:
            protokoll.neue_frage()
            protokoll.eintrag("Code", f"Getippt: {text}")
        try:
            while True:
                if _pausiert and text is None:     # getippt geht auch pausiert, Zuhoeren nicht
                    break
                if text is None:
                    if pcm is None:
                        if folge:
                            await _zustand("folgefrage", "Antwort fertig, Folgefragen Fenster",
                                           sekunden=config.FOLGEFRAGE_S)
                        else:
                            await _zustand("hoert", "nach Unterbrechen" if nach_unterbrechung else "Gespräch beginnt")
                        warten = config.FOLGEFRAGE_S if folge else config.WARTEN_AUF_SPRACHE_S
                        vorlauf = 0.0 if folge else _vorlauf_holen()
                        mindest = config.FOLGEFRAGE_AB_S if folge else 0.1
                        try:
                            pcm = await asyncio.to_thread(_aufnehmen_wach, warten, mindest, None, None, vorlauf)
                        except audio.MikroFehler as fehler:
                            await _kein_mikro(str(fehler))
                            break
                        marken = {"aufnahme_ende": time.perf_counter(),
                                  "letztes_wort": audio.zeit_letztes_wort}
                        if not pcm or _pausiert:
                            protokoll.eintrag("Ohr", "Folgefragen Fenster zu, nichts gesagt" if folge
                                              else "Nichts gehört")
                            if not folge and not _pausiert:
                                await _zustand("wartet", "nichts gehört", "Nichts gehoert.")
                            break
                    await _zustand("erkennt", "Oliver hat geredet")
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
                        roh = await asyncio.to_thread(_erkennen, pcm)
                    marken["text_fertig"] = time.perf_counter()
                    text = _ohne_wakeword(roh)
                    # Sprechdauer ohne den Rand, den die Aufnahme vorne und hinten dazugibt
                    dauer_s = len(pcm) / 2 / config.SAMPLERATE - 0.5
                    if text and _nur_name(roh, nach_unterbrechung, marken.get("letztes_wort"), dauer_s):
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
                    als_folge, pcm, folge = folge, None, False
                    if fortsetzung_von:
                        # 6h: Oliver hat beim Nachdenken weitergeredet. Beide Teile sind eine Frage.
                        # Im Fenster steht sie als ein Eintrag mit dem ganzen Text (6i).
                        text = f"{fortsetzung_von} {text}".strip() if text else fortsetzung_von
                        await ereignis("fortsetzung", f"Weitergeredet, zusammen gefragt: {text}")
                        fortsetzung_von = None
                        await _senden("erkannt", text=text,
                                      sekunden=_abschnitt(marken, "aufnahme_ende", "text_fertig"))
                    elif roh.strip():          # Verworfenes erscheint nicht als "(nichts verstanden)"
                        await _senden("erkannt", text=roh,
                                      sekunden=_abschnitt(marken, "aufnahme_ende", "text_fertig"))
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
                    await _zustand("wartet", "Stoppwort", "Okay, still.")
                    await _senden("still")
                    return

                # Offener Hinweis zu einer abgebrochenen Sonnet-Antwort: dann antwortet Sonnet direkt (6j)
                offen = next((h for h in _hinweise if h.get("gehirn") == "stark"), None)
                wahl = waehlen(text, letzte_wahl, als_folge,
                               unterbrochen=Wahl("stark", "unterbrochen") if offen else None)
                await ereignis("gehirn", f"{wahl.modell.capitalize()} antwortet ({wahl.grund})")
                ausgang = await _antworten(text, marken, wahl, eigene_worte=not meldung)
                meldung = False
                if isinstance(ausgang, tuple) and ausgang[0] == "fortsetzung":
                    fortsetzung_von = text     # noch nicht ins Gedaechtnis, erst die ganze Frage
                letzte_wahl, als_folge = wahl, False
                text = None
                protokoll.eintrag("Code", f"Ausgang: {ausgang[0] if isinstance(ausgang, tuple) else ausgang}")
                if not (isinstance(ausgang, tuple) and ausgang[0] == "fortsetzung"):
                    protokoll.neue_frage()     # was jetzt kommt, ist eine neue Frage
                if ausgang == "still":
                    await _zustand("wartet", "Stoppwort oder Ruhe gewünscht", "Okay, still.")
                    await _senden("still")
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
                await _zustand("pausiert", "Gespräch zu Ende, Zuhören pausiert")
            elif ablauf.jetzt() not in ("wartet", "kein_mikro"):
                await _zustand("wartet", "Gespräch zu Ende")


# ---------------------------------------------------------------- Ausloeser

def ausloesen(woher: str) -> None:
    """Wake Word, Taste oder Fenster. Darf aus jedem Faden aufgerufen werden.

    Wartet Jarvis, beginnt ein Gespraech. Antwortet er gerade, wird unterbrochen
    und gleich zugehoert. Hoert er schon zu, passiert nichts.
    """
    _loop.call_soon_threadsafe(_ausloesen_hier, woher)


_vorlauf = 0.0      # Vorlauf fuer die naechste Aufnahme, nach dem Wake Word


def _vorlauf_holen() -> float:
    global _vorlauf
    wert, _vorlauf = _vorlauf, 0.0
    return wert


def _ausloesen_hier(woher: str) -> None:
    global _vorlauf, _wakeword_zeit
    if _pausiert:
        return
    if woher == "Wake Word":
        _wakeword_zeit = time.perf_counter()     # auch waehrend einer Aufnahme, fuer _nur_name
    # Nach dem Wake Word redet man oft ohne Pause weiter. Der Anfang davon
    # lief schon, bevor die Aufnahme startet, darum ein Stueck Vorlauf.
    vorlauf = config.WAKEWORD_VORLAUF_S if woher == "Wake Word" else 0.0
    if not _belegt.locked():
        _vorlauf = vorlauf
        protokoll.neue_frage()
        _aufgabe(ereignis("ausloeser", f"{woher}: Gespräch beginnt"))
        _aufgabe(_gespraech())
    elif _unterbrechen is not None and not ablauf.hoert_gerade():
        _vorlauf = vorlauf
        _aufgabe(ereignis("unterbrechen", f"Unterbrochen durch {woher}"))
        _unterbrechen()


def pausieren(an: bool) -> None:
    """Zuhoeren pausieren oder fortsetzen. Darf aus jedem Faden aufgerufen werden."""
    _loop.call_soon_threadsafe(_pausieren_hier, an)


def _pausieren_hier(an: bool) -> None:
    global _pausiert
    _pausiert = an
    if an and _unterbrechen is not None:
        _unterbrechen()
    if an or not _belegt.locked():
        _aufgabe(_zustand("pausiert" if an else "wartet",
                          "Zuhören pausiert" if an else "Zuhören fortgesetzt"))


async def _verbindung(ws) -> None:
    _fenster.append(ws)
    try:
        await ws.send(json.dumps({"typ": "zustand", "zustand": ablauf.jetzt(),
                                  "text": ablauf.TEXTE[ablauf.jetzt()]}))
        await ws.send(json.dumps({"typ": "status", "text": ablauf.TEXTE[ablauf.jetzt()]}))
        await ws.send(json.dumps({"typ": "mikro", "name": _mikro_jetzt}))
        async for nachricht in ws:
            try:
                daten = json.loads(nachricht)
            except json.JSONDecodeError:
                continue
            if daten.get("typ") == "zuhoeren":
                _ausloesen_hier("Fenster")
            elif daten.get("typ") == "text":
                text = str(daten.get("text", "")).strip()
                if text and not _belegt.locked():
                    _aufgabe(_gespraech(text))
            elif daten.get("typ") == "pausieren":
                _pausieren_hier(bool(daten.get("an")))
    finally:
        _fenster.remove(ws)


# ---------------------------------------------------------------- Mikro

async def _kein_mikro(grund: str) -> None:
    """Zeigt im Fenster und im Tray, dass kein Mikro da ist."""
    if ablauf.jetzt() != "kein_mikro":
        print(f"Kein Mikro: {grund}")
        await _zustand("kein_mikro", f"kein Mikro ({grund})")
        await ereignis("mikro", f"Kein Mikro ({grund})")


async def _mikro_wachen() -> None:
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
            await _senden("mikro", name=name)
            if ablauf.jetzt() in ("wartet", "pausiert"):
                tray.zustand(ablauf.jetzt(), ablauf.TEXTE[ablauf.jetzt()])     # Tray Text mit Mikro auffrischen
        if fehler and not _belegt.locked() and not _pausiert:
            await _kein_mikro(fehler)
        elif not fehler and ablauf.jetzt() == "kein_mikro":
            print("Mikro wieder da")
            await ereignis("mikro", "Mikro wieder da")
            await _zustand("wartet", "Mikro wieder da")
        await asyncio.sleep(config.MIKRO_PRUEFEN_S)


_mikro_jetzt: str | None = None


# ---------------------------------------------------------------- Start

_meldungen: asyncio.Queue | None = None


def _meldung_vom_gedaechtnis(art: str, text: str, nr: int) -> None:
    """Vom Schreiber (eigener Faden): eine Rueckfrage oder ein Fehler beim Speichern."""
    if _loop is not None and _meldungen is not None:
        _loop.call_soon_threadsafe(_meldungen.put_nowait, (art, text, nr))


async def _meldungen_sagen() -> None:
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


def _notsaetze_erzeugen() -> None:
    """Erzeugt die Notsaetze fuer lange Suchen einmal beim Start, damit sie ohne Wartezeit kommen.
    (Das Fuellwort "Moment." fuer Sonnet ist seit 6i ganz weg, Olivers Wunsch.)"""
    _suchwoerter.clear()
    for wort in config.SUCHE_WOERTER:
        _suchwoerter.append(tts.erzeugen(wort))


def fenster_oeffnen() -> None:
    webbrowser.open(f"{FENSTER.as_uri()}?port={config.WS_PORT}")


_ende: asyncio.Future | None = None


def beenden() -> None:
    """Jarvis sauber beenden. Darf aus jedem Faden aufgerufen werden (z. B. Tray Menue)."""
    if _loop is not None and _ende is not None:
        _loop.call_soon_threadsafe(lambda: _ende.done() or _ende.set_result(None))


async def dienst(fenster: bool = True, taste: bool = True, bereit: asyncio.Event | None = None,
                 mit_tray: bool = True) -> None:
    """Laedt alles und laeuft, bis beenden() kommt oder die Aufgabe abgebrochen wird.

    fenster:  Browser Fenster beim Start oeffnen
    taste:    die Taste fuer ueberall einrichten (im Ablauftest aus)
    bereit:   wird gesetzt, sobald Jarvis zuhoert
    mit_tray: Symbol neben der Uhr (im Ablauftest aus)
    """
    global _loop, _ende
    _loop = asyncio.get_running_loop()
    _ende = _loop.create_future()
    if mit_tray:
        tray.starten(fenster_oeffnen, pausieren, beenden)
    protokoll.aufraeumen()
    protokoll.eintrag("Code", "Jarvis startet", 0)
    print("Lade Modelle und starte Claude ...")
    audio._vad_modell()
    stt.laden()
    tts.laden()
    _notsaetze_erzeugen()
    global _meldungen
    _meldungen = asyncio.Queue()
    gedaechtnis.bei_meldung(_meldung_vom_gedaechtnis)
    _aufgabe(_meldungen_sagen())
    gedaechtnis.einrichten()
    stt.wortschatz_quelle(lambda: ", ".join(dict.fromkeys(config.STT_WORTSCHATZ + gedaechtnis.namen())))
    brain.bei_werkzeug(_werkzeug_benutzt)
    # Alle Gehirne aufwaermen, das Standardgehirn zuletzt: dann ist es fuer die erste Frage schon eingestellt
    for name in sorted(config.GEHIRNE, key=lambda n: n == config.GEHIRN_STANDARD):
        brain.vorbereiten(config.GEHIRNE[name])
    if taste:
        import keyboard
        keyboard.add_hotkey(config.TASTE_ZUHOEREN, lambda: ausloesen("Taste"))
    if config.WAKEWORD_AN:
        # Das Wake Word hoert auch waehrend einer Aufnahme mit. Ausloesen kann es dann nichts
        # (siehe _ausloesen_hier), aber so weiss Jarvis, ob nur "Hey Jarvis" gesagt wurde.
        wakeword.starten(lambda: ausloesen("Wake Word"), darf=lambda: not _pausiert)
    async with serve(_verbindung, config.WS_HOST, config.WS_PORT):
        print(f"Bereit. Fenster: {FENSTER}")
        print(f"Zuhoeren: Leertaste im Fenster, ueberall {config.TASTE_ZUHOEREN}"
              + (', oder "Hey Jarvis"' if config.WAKEWORD_AN else ""))
        if fenster:
            fenster_oeffnen()
        if bereit is not None:
            bereit.set()
        waechter = asyncio.create_task(_mikro_wachen())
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
