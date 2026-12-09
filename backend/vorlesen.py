"""Liest eine Antwort Satz fuer Satz vor, waehrend sie noch ankommt.

Ablauf mit zwei Faeden:
  Text Stuecke -> Saetze -> [Faden 1: Ton erzeugen] -> [Faden 2: abspielen]
Waehrend Satz 1 laeuft, entsteht Satz 2 schon. So gibt es keine Luecken.
"""

import queue
import re
import threading
import time

from backend import protokoll, tts

# Satzende: . ! ? oder … gefolgt von Leerraum.
_SATZENDE = re.compile(r"[.!?…]+[\"')»]*\s+")
# Kein Satzende nach Kuerzeln, einzelnen Buchstaben ("z. B.", "d. h.")
# oder nach einer Zahl ("1. Mai", "22. November")
_KUERZEL = re.compile(r"(\b([a-z]|bzw|ca|usw|etc|evtl|ggf|inkl|Nr|Dr|Hr|Fr|St)\.|\d\.)$", re.IGNORECASE)
# Nur fuer das allererste Stueck: auch ein Komma mit Leerraum danach zaehlt als Ende.
# "3,5" hat keinen Leerraum nach dem Komma und wird darum nicht geschnitten.
_ERSTES_ENDE = re.compile(r"(?:[.!?…]+[\"')»]*|,)\s+")


class SatzSammler:
    """Sammelt Text Stuecke und gibt fertige Saetze heraus.

    Das erste Stueck endet schon beim ersten Komma, damit Jarvis frueher
    anfaengt zu reden. Danach wird nur noch bei ganzen Saetzen geschnitten.
    """

    def __init__(self):
        self.puffer = ""
        self.erstes = True

    def dazu(self, stueck: str) -> list[str]:
        self.puffer += stueck
        saetze = []
        start = 0
        if self.erstes:
            treffer = next((t for t in _ERSTES_ENDE.finditer(self.puffer)
                            if not _KUERZEL.search(self.puffer[:t.end()].rstrip())), None)
            if treffer is None:
                return []
            saetze.append(self.puffer[:treffer.end()].strip())
            start = treffer.end()
            self.erstes = False
        for treffer in _SATZENDE.finditer(self.puffer, start):
            kandidat = self.puffer[start:treffer.end()]
            if _KUERZEL.search(kandidat.rstrip()):
                continue
            if kandidat.strip():
                saetze.append(kandidat.strip())
            start = treffer.end()
        self.puffer = self.puffer[start:]
        return saetze

    def rest(self) -> list[str]:
        rest, self.puffer = self.puffer.strip(), ""
        self.erstes = False
        return [rest] if rest else []


class Vorleser:
    """Nimmt Saetze an und spricht sie der Reihe nach. Merkt sich die Zeitpunkte."""

    def __init__(self, bei_erstem_ton=None, bei_satz=None, leise: bool = False):
        """bei_erstem_ton wird (aus einem eigenen Faden) aufgerufen, wenn der erste Ton beginnt.
        bei_satz(nr, satz, info, start) (9a): ein Satz ist ab start (time.time()) zu hoeren, info hat die
        Woerter mit ihren Zeiten (tts.erzeugen_mit_woertern). Fuer die App.
        leise (9a, "Getippt heisst leise"): nichts sprechen. Jeder Satz gilt als gesagt, sobald er da ist
        (Oliver liest ihn), es gibt keinen ersten Ton."""
        self.bei_erstem_ton = bei_erstem_ton
        self.bei_satz = bei_satz
        self.leise = leise
        self.angefangen_woerter = 0              # beim Abbruch: so viele Woerter des angefangenen Satzes waren zu hoeren
        self._abbruch_zeit: float | None = None  # time.time() beim Abbruch
        self.saetze: queue.Queue = queue.Queue()
        self.toene: queue.Queue = queue.Queue()
        self.erster_satz_da: float | None = None     # erster ganzer Satz von Claude
        self.erster_satz_erzeugt: float | None = None
        self.erster_ton: float | None = None         # Wiedergabe beginnt
        self.fertig = threading.Event()
        self.abgebrochen = threading.Event()
        self.gesprochen: list[str] = []          # Saetze, die ganz abgespielt wurden
        self.angefangen: str | None = None       # Satz, der beim Abbruch gerade lief
        self.nr = protokoll.nummer()             # Nummer der Frage im Ablaufprotokoll
        # Gesetzt, solange Oliver redet, bevor der erste echte Satz lief: dann nicht anfangen zu sprechen
        # (6h). Ist es eine Fortsetzung, wird abgebrochen, sonst geht es danach normal weiter.
        self.halten = threading.Event()
        self._erzeuger = threading.Thread(target=self._erzeugen, daemon=True)
        self._spieler = threading.Thread(target=self._spielen, daemon=True)
        self._erzeuger.start()
        self._spieler.start()

    def satz(self, satz: str) -> None:
        if self.erster_satz_da is None:
            self.erster_satz_da = time.perf_counter()
        self.saetze.put(satz)

    def einschub(self, ton, rate: int, text: str = "") -> None:
        """Spielt einen fertigen Ton mitten in der Antwort ab, z. B. den Notsatz waehrend einer
        Suche. Zaehlt nicht als Teil der Antwort und nicht als erster Ton."""
        if not self.abgebrochen.is_set() and not self.leise:
            self.toene.put(("", ton, rate, text, None))

    def ende(self) -> None:
        """Keine weiteren Saetze mehr. Was noch da ist, wird fertig gesprochen."""
        self.saetze.put(None)

    def abbrechen(self) -> None:
        """Sofort still sein. Was noch nicht gesprochen ist, faellt weg."""
        if self._abbruch_zeit is None:
            self._abbruch_zeit = time.time()
        self.abgebrochen.set()
        tts.stoppen()
        # Abspielen sofort beenden, ohne auf den Satz zu warten, der gerade erzeugt wird
        self.toene.put(None)

    def warten(self) -> None:
        # Nach einem Abbruch immer wieder stoppen, falls ein Satz genau
        # in dem Moment noch angefangen hat
        while not self.fertig.wait(0.05):
            if self.abgebrochen.is_set():
                tts.stoppen()

    def _erzeugen(self) -> None:
        while (satz := self.saetze.get()) is not None:
            if self.abgebrochen.is_set():
                continue
            if self.leise:
                self.toene.put((satz, None, 0, satz, None))
                continue
            try:
                ton, rate, info = tts.erzeugen_mit_woertern(satz)
            except Exception as fehler:
                print(f"Stimme: Satz nicht erzeugt ({fehler}): {satz}")
                continue
            if self.erster_satz_erzeugt is None:
                self.erster_satz_erzeugt = time.perf_counter()
            self.toene.put((satz, ton, rate, satz, info))
        self.toene.put(None)

    def _spielen(self) -> None:
        while (eintrag := self.toene.get()) is not None:
            if self.abgebrochen.is_set():
                continue
            satz, ton, rate, text, info = eintrag
            if ton is None:               # leise (9a): gilt als gesagt, Oliver liest es
                self.gesprochen.append(satz)
                protokoll.eintrag("Stimme", f'Leise, nur als Text: "{satz}"', self.nr)
                continue
            if satz == "":                # Einschub: nur abspielen, nicht als Antwort zaehlen
                try:
                    tts.abspielen(ton, rate)
                    protokoll.eintrag("Stimme", f'Notsatz gesprochen: "{text}"', self.nr)
                except Exception as fehler:
                    protokoll.eintrag("Stimme", f"FEHLER beim Einschub: {fehler}", self.nr)
                continue
            if self.erster_ton is None:
                ende = time.monotonic() + 15        # Sicherheit, falls das Freigeben ausbleibt
                while self.halten.is_set() and not self.abgebrochen.is_set() and time.monotonic() < ende:
                    time.sleep(0.02)
                if self.abgebrochen.is_set():
                    self.angefangen = None
                    continue
                self.erster_ton = time.perf_counter()
                if self.bei_erstem_ton is not None:
                    self.bei_erstem_ton()
            start = [None]

            def beim_start(zeit, satz=satz, info=info):
                start[0] = zeit
                if self.bei_satz is not None and info is not None:
                    self.bei_satz(len(self.gesprochen), satz, info, zeit)
            try:
                tts.abspielen(ton, rate, beim_start=beim_start)
            except Exception as fehler:
                protokoll.eintrag("Stimme", f"FEHLER beim Abspielen: {fehler}", self.nr)
            if self.abgebrochen.is_set():
                self.angefangen = satz
                # 9a: wie viele Woerter waren bis zum Abbruch zu hoeren (begonnen vor dem Abbruch)
                if start[0] is not None and info and self._abbruch_zeit is not None:
                    gehoert_s = self._abbruch_zeit - start[0]
                    self.angefangen_woerter = sum(1 for w in info["woerter"] if w["t"] <= gehoert_s)
                protokoll.eintrag("Stimme", f'Abgebrochen mitten in: "{satz}" (nach {self.angefangen_woerter} Wörtern)',
                                  self.nr)
            else:
                self.gesprochen.append(satz)
                protokoll.eintrag("Stimme", f'Gesprochen: "{satz}"', self.nr)
        self.fertig.set()
