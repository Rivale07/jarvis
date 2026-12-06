"""Liest eine Antwort Satz fuer Satz vor, waehrend sie noch ankommt.

Ablauf mit zwei Faeden:
  Text Stuecke -> Saetze -> [Faden 1: Ton erzeugen] -> [Faden 2: abspielen]
Waehrend Satz 1 laeuft, entsteht Satz 2 schon. So gibt es keine Luecken.
"""

import queue
import re
import threading
import time

from backend import tts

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

    def __init__(self, bei_erstem_ton=None):
        """bei_erstem_ton wird (aus einem eigenen Faden) aufgerufen, wenn der erste Ton beginnt."""
        self.bei_erstem_ton = bei_erstem_ton
        self.saetze: queue.Queue = queue.Queue()
        self.toene: queue.Queue = queue.Queue()
        self.erster_satz_da: float | None = None     # erster ganzer Satz von Claude
        self.erster_satz_erzeugt: float | None = None
        self.erster_ton: float | None = None         # Wiedergabe beginnt
        self.fertig = threading.Event()
        self.abgebrochen = threading.Event()
        self.gesprochen: list[str] = []          # Saetze, die ganz abgespielt wurden
        self.angefangen: str | None = None       # Satz, der beim Abbruch gerade lief
        self.fuellwort_abbrechen = True          # kommt die Antwort, waehrend das Fuellwort laeuft
        self._fuell_lock = threading.Lock()
        self._fuell_laeuft = False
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

    def fuellwort(self, ton, rate: int) -> None:
        """Spielt einen fertigen Ton (z. B. "Moment.") vor der Antwort ab.
        Zaehlt nicht als Teil der Antwort und nicht als erster Ton."""
        if not self.abgebrochen.is_set():
            self.toene.put((None, ton, rate))

    def einschub(self, ton, rate: int) -> None:
        """Spielt einen fertigen Ton mitten in der Antwort ab, z. B. "Ich schau kurz nach."
        waehrend einer Suche. Zaehlt nicht als Teil der Antwort und nicht als erster Ton,
        faellt aber anders als das Fuellwort nicht weg, wenn schon Saetze da waren."""
        if not self.abgebrochen.is_set():
            self.toene.put(("", ton, rate))

    def ende(self) -> None:
        """Keine weiteren Saetze mehr. Was noch da ist, wird fertig gesprochen."""
        self.saetze.put(None)

    def abbrechen(self) -> None:
        """Sofort still sein. Was noch nicht gesprochen ist, faellt weg."""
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
            try:
                ton, rate = tts.erzeugen(satz)
            except Exception as fehler:
                print(f"Stimme: Satz nicht erzeugt ({fehler}): {satz}")
                continue
            if self.erster_satz_erzeugt is None:
                self.erster_satz_erzeugt = time.perf_counter()
                # Die Antwort wartet nicht, bis "Moment." fertig ist (Test 2026-11-30: 0,5 bis 0,85 s verloren)
                with self._fuell_lock:
                    if self._fuell_laeuft and self.fuellwort_abbrechen:
                        tts.stoppen()
            self.toene.put((satz, ton, rate))
        self.toene.put(None)

    def _spielen(self) -> None:
        while (eintrag := self.toene.get()) is not None:
            if self.abgebrochen.is_set():
                continue
            satz, ton, rate = eintrag
            if satz is None:              # Fuellwort: nur abspielen, nichts merken
                with self._fuell_lock:
                    if self.erster_satz_erzeugt is not None:
                        continue          # Antwort ist schon da, Fuellwort faellt weg
                    self._fuell_laeuft = True
                try:
                    tts.abspielen(ton, rate)
                except Exception as fehler:
                    print(f"Stimme: Fuellwort fehlgeschlagen ({fehler})")
                with self._fuell_lock:
                    self._fuell_laeuft = False
                continue
            if satz == "":                # Einschub: nur abspielen, nichts merken
                try:
                    tts.abspielen(ton, rate)
                except Exception as fehler:
                    print(f"Stimme: Einschub fehlgeschlagen ({fehler})")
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
            try:
                tts.abspielen(ton, rate)
            except Exception as fehler:
                print(f"Stimme: Abspielen fehlgeschlagen ({fehler})")
            if self.abgebrochen.is_set():
                self.angefangen = satz
            else:
                self.gesprochen.append(satz)
        self.fertig.set()
