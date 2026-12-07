"""Hoeren (6k aus main.py): aufnehmen mit wacher Grafikkarte, schlaueres Satzende, und den erkannten
Text pruefen (nur der Name? ein Stoppwort?). Entscheidet nichts ueber die Bedeutung, nur ueber
Wake Word und ganz eindeutige Stoppwoerter (Grundsatz "Bedeutung erkennt die KI")."""

import re
import threading
import time

from backend import audio, config, stt

# Nur ganz eindeutige Stoppwoerter, als Abkuerzung (kosten so nichts). Alles andere ("passt schon",
# "lass gut sein", "okay reicht") geht an Haiku, und der erkennt selbst, ob Oliver nur Ruhe will
# (Grundsatz "Bedeutung erkennt die KI", 2026-12-03).
_STOPPWOERTER = {"stopp", "stop", "ruhe", "sei still", "halt"}
# Auch so, wie Whisper "Jarvis" manchmal verhoert ("Hi Chavez" kam mit Olivers Stimme vor)
_NAME = (r"(jarvis|javis|jervis|jarvi|jarwis|tschavis|dscharwis|dscharvis|tscharwis|"
         r"chavez|chaves|chavis|tschavez|scharwis|charvis|tscharvis)")
_WAKEWORD_VORNE = re.compile(rf"^\W*((hey|hei|he|ey|hi)\W+)?{_NAME}\b\W*", re.IGNORECASE)


# ---------------------------------------------------------------- Text pruefen

def ohne_wakeword(text: str) -> str:
    """Nimmt ein "Hey Jarvis" am Anfang weg. Kommt vor, wenn es mit aufgenommen wurde."""
    return _WAKEWORD_VORNE.sub("", text).strip()


wakeword_zeit = -100.0      # wann das Wake Word zuletzt angeschlagen hat (perf_counter)
_NUR_GRUSS_UND_WORT = re.compile(r"^\W*(hey|hei|he|ey|hi)\W+[\w-]+\W*$", re.IGNORECASE)


_NAME_GANZ = re.compile(rf"^{_NAME}$")
_RUFEN = {"hey", "hei", "he", "ey", "hi", "hai", "hallo", "hello", "na", "jo", "yo", "du"}


def nur_name(roh: str, nach_unterbrechung: bool, letztes_wort: float | None, dauer_s: float) -> bool:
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
    if (letztes_wort is not None and letztes_wort - 0.3 <= wakeword_zeit <= letztes_wort + 1.5
            and dauer_s <= 1.5 and len(woerter) <= 3):
        return True
    eben = nach_unterbrechung or time.perf_counter() - wakeword_zeit < 4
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
    return klingt_fertig(ohne_wakeword(text) or text)


def _satzende():
    if not config.SATZENDE_SCHLAU:
        return None
    return (config.SATZENDE_KURZ_S, config.SATZENDE_LANG_S, _probe_erkennen)


def erkennen(pcm: bytes) -> str:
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


# ---------------------------------------------------------------- Hoeren

def _wecken_beim_reden(stopp: threading.Event) -> None:
    """Wartet, bis das Reden beginnt, und haelt dann die Erkennung wach.
    Endet, sobald die Aufnahme vorbei ist. Ohne Reden passiert nichts."""
    while not stopp.is_set():
        if audio.sprache_begonnen.wait(0.05):
            stt.wach_halten(stopp)
            return


def aufnehmen_wach(warten_s: float | None, mindest_s: float = 0.1,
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


