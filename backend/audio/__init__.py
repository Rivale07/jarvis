"""Mikro aufnehmen und erkennen, wann fertig geredet wurde.

Alles vom Mikro laeuft ueber einen Verteiler mit einem einzigen Strom.
Mehrere Teile hoeren gleichzeitig mit (Wake Word, Aufnahme, Unterbrechen).
Im Testmodus kommt der Ton nicht vom Mikro, sondern aus eingespielten
Aufnahmen (siehe test_modus und einspielen).
"""

import math
import queue
import threading
import time
from collections import deque
from collections.abc import Callable

import numpy as np
import sounddevice as sd

from backend import config


def _umrechnen(signal: np.ndarray, rate_von: int, rate_nach: int) -> np.ndarray:
    """Rechnet ein Mono Signal auf eine andere Abtastrate um.

    Vorher wird mit einem einfachen Tiefpass gefiltert, damit beim
    Herunterrechnen keine Stoergeraeusche (Aliasing) entstehen.
    """
    if rate_von == rate_nach:
        return signal.astype(np.float32)
    if rate_nach < rate_von:
        grenze = 0.45 * rate_nach / rate_von      # knapp unter der neuen Nyquist Grenze
        n = np.arange(-32, 33)
        filter_ = 2 * grenze * np.sinc(2 * grenze * n) * np.hamming(len(n))
        signal = np.convolve(signal, filter_ / filter_.sum(), mode="same")
    dauer = len(signal) / rate_von
    zeiten_alt = np.arange(len(signal)) / rate_von
    zeiten_neu = np.arange(int(dauer * rate_nach)) / rate_nach
    return np.interp(zeiten_neu, zeiten_alt, signal).astype(np.float32)


# PortAudio neu aufsetzen (damit ein neues Mikro sichtbar wird) und Ton abspielen duerfen
# nie gleichzeitig laufen. Absturz 2026-12-01 (Heap kaputt, 0xc0000374, ntdll.dll): Pa_Terminate
# gibt alle offenen Stroeme frei, auch den der Stimme. Die Stimme haelt diese Sperre, solange
# ihr Strom offen ist (tts/piper.py spielen_echt).
WIEDERGABE_LOCK = threading.RLock()
_NEU_ABSTAND_S = 5.0
_neu_zuletzt = 0.0
_neu_wartend = 0                  # wie viele gerade aufs Neuaufsetzen warten
_neu_zaehler_lock = threading.Lock()


def _neu_wartet() -> bool:
    return _neu_wartend > 0


class wiedergabe_sperre:
    """Fuer die Stimme, um einen Satz herum: haelt WIEDERGABE_LOCK, macht aber vorher Platz,
    wenn PortAudio gerade neu aufgesetzt werden will.

    Olivers Test 6e: Die Sperre ist nicht fair. Der Vorleser gab sie nach einem Satz frei und
    holte sie fuer den naechsten sofort wieder, das Neuaufsetzen (und damit das Mikro) kam
    erst nach der ganzen Antwort dran. Jetzt wartet der Vorleser vor dem naechsten Satz,
    bis das Neuaufsetzen durch ist. Das Mikro ist so spaetestens nach dem laufenden Satz zurueck.
    """

    def __enter__(self):
        while True:
            while _neu_wartet():
                time.sleep(0.01)
            WIEDERGABE_LOCK.acquire()
            if not _neu_wartet():
                return self
            WIEDERGABE_LOCK.release()     # genau jetzt will jemand neu aufsetzen: vorlassen

    def __exit__(self, *_):
        WIEDERGABE_LOCK.release()
        return False


def _portaudio_neu(erzwingen: bool = False) -> bool:
    """Liest die Geraeteliste von PortAudio frisch ein, sicher fuer die Wiedergabe.
    Ohne erzwingen hoechstens alle _NEU_ABSTAND_S. Gibt zurueck, ob neu aufgesetzt wurde.
    Der Mikro Strom muss vorher geschlossen sein (machen die Aufrufer).
    Laeuft gerade ein Satz, wird bis zu dessen Ende gewartet, der naechste wartet dann."""
    global _neu_zuletzt, _neu_wartend
    if not erzwingen and time.monotonic() - _neu_zuletzt < _NEU_ABSTAND_S:
        return False
    with _neu_zaehler_lock:
        _neu_wartend += 1
    try:
        with WIEDERGABE_LOCK:
            sd._terminate()
            sd._initialize()
            _neu_zuletzt = time.monotonic()
    finally:
        with _neu_zaehler_lock:
            _neu_wartend -= 1
    return True


def _mikros_jetzt() -> list[str] | None:
    """Namen der Mikros, die Windows gerade kennt. Immer aktuell, anders als die Liste von
    PortAudio, die nur beim Start eingelesen wird. None, wenn das nicht abfragbar ist."""
    if not hasattr(__import__("ctypes"), "windll"):
        return None
    import ctypes
    from ctypes import wintypes

    class _Caps(ctypes.Structure):
        _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                    ("szPname", wintypes.WCHAR * 32), ("dwFormats", wintypes.DWORD),
                    ("wChannels", wintypes.WORD), ("wReserved1", wintypes.WORD)]
    try:
        winmm = ctypes.windll.winmm
        namen = []
        for i in range(winmm.waveInGetNumDevs()):
            caps = _Caps()
            if winmm.waveInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                namen.append(caps.szPname)
        return namen
    except Exception:
        return None


class MikroFehler(Exception):
    """Kein Mikro da, oder es ist waehrend des Hoerens verschwunden."""


# Kommt in die Warteschlangen der Abonnenten, wenn das Mikro wegfaellt
_WEG = object()


class _Verteiler:
    """Ein Strom vom Mikro (oder im Testmodus aus Dateien), verteilt an alle Abonnenten.

    Jeder Abonnent bekommt eine eigene Warteschlange mit Bloecken von etwa
    100 ms, float32, mit der Rate aus rate().

    Erholt sich selbst: Ist beim Start kein Mikro da (Headset beim Anmelden noch nicht
    bereit), wird die Geraeteliste bei jedem neuen Versuch frisch eingelesen. Ohne das
    sieht PortAudio ein spaeter angestecktes Mikro nie (Autostart Fehler 2026-11-30:
    "Error querying device -1" bis zum Beenden). Kommen laenger keine Bloecke mehr
    (Headset abgesteckt), wird der Strom geschlossen und die Abonnenten bekommen
    MikroFehler, damit sie neu anfangen.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.abos: list[queue.Queue] = []
        self.rate: int | None = None
        self.test = False
        self.laeuft = False
        self.fehler: str | None = None            # Grund, warum kein Mikro laeuft
        self.name: str | None = None              # welches Mikro gerade laeuft
        self._mikros: list[str] | None = None     # Liste von Windows beim letzten Blick
        self._strom = None
        self._letzter_block = 0.0
        self._waechter = False
        self._test_puffer = np.zeros(0, dtype=np.float32)
        self._test_lock = threading.Lock()
        self.zuletzt: deque = deque(maxlen=12)    # die letzten ca. 1,2 s, fuer den Vorlauf
        self.pegel = 0.0                          # Effektivwert des letzten Blocks (9a)

    def _verteilen(self, block: np.ndarray) -> None:
        # 9a: Pegel (Effektivwert) des letzten Blocks, fuer das Hologramm beim Zuhoeren. Aendert nichts am Hoeren.
        self.pegel = float(np.sqrt(np.mean(block * block))) if len(block) else 0.0
        with self.lock:
            self._letzter_block = time.monotonic()
            self.zuletzt.append(block)
            for q in self.abos:
                q.put(block)

    def _starten(self) -> None:
        if self.laeuft:
            return
        if self.test:
            self.rate = config.SAMPLERATE
            threading.Thread(target=self._test_takt, daemon=True).start()
            self.laeuft = True
            return
        try:
            try:
                self._oeffnen()
            except Exception:
                # Geraeteliste neu einlesen, vielleicht ist das Mikro inzwischen da oder ein anderes
                self._strom_weg()
                if not _portaudio_neu():
                    raise
                self._oeffnen()
        except Exception as fehler:
            self.fehler = str(fehler)
            raise MikroFehler(self.fehler) from fehler
        self.fehler = None
        self._letzter_block = time.monotonic()
        self.laeuft = True
        if not self._waechter:
            self._waechter = True
            threading.Thread(target=self._wachen, daemon=True).start()

    def _strom_weg(self) -> None:
        """Einen halb geoeffneten Strom schliessen, bevor PortAudio neu aufgesetzt wird."""
        strom, self._strom = self._strom, None
        if strom is not None:
            try:
                strom.close()
            except Exception:
                pass

    def _oeffnen(self) -> None:
        geraet = sd.query_devices(config.MIKRO_GERAET, kind="input")
        self.rate = int(geraet["default_samplerate"])
        self._strom = sd.InputStream(
            samplerate=self.rate, channels=1, dtype="float32", blocksize=self.rate // 10,
            device=config.MIKRO_GERAET, callback=lambda d, f, z, s: self._verteilen(d[:, 0].copy()))
        self._strom.start()
        self.name = geraet["name"]
        self._mikros = _mikros_jetzt()

    def _schliessen(self, grund: str, abos_wecken: bool) -> None:
        """Strom zu. abos_wecken: Abonnenten bekommen MikroFehler und fangen neu an.
        Nur noetig, wenn sich die Rate aendern kann. Muss unter self.lock laufen."""
        self.fehler = grund
        self.laeuft = False
        strom, self._strom = self._strom, None
        if abos_wecken:
            for q in self.abos:
                q.put(_WEG)
        if strom is not None:
            try:
                strom.close()
            except Exception:
                pass

    def _wachen(self) -> None:
        """Merkt, wenn vom Mikro nichts mehr kommt oder Mikros dazukommen oder wegfallen.

        Abgesteckt merkt man nicht an fehlenden Bloecken (Test 2026-11-30: Windows liefert
        einfach weiter, Jarvis zeigte nie "Kein Mikro"). Darum wird die Liste der Mikros von
        Windows verglichen. Aendert sie sich, wird neu geoeffnet, und zwar das Mikro, das
        Windows jetzt als Standard hat. Nach dem Einstecken ist das wieder das Headset.
        """
        while True:
            time.sleep(1.0)
            mikros = _mikros_jetzt()
            with self.lock:
                if not self.laeuft:
                    continue
                if mikros is not None and self._mikros is not None and mikros != self._mikros:
                    self._gewechselt(mikros)
                    continue
                if time.monotonic() - self._letzter_block >= config.MIKRO_STILL_S:
                    self.name = None
                    self._schliessen("Vom Mikro kommt nichts mehr", abos_wecken=True)

    def _gewechselt(self, mikros: list[str]) -> None:
        """Mikros haben gewechselt: zu, PortAudio neu, das Standard Mikro oeffnen.
        Muss unter self.lock laufen. Bis es fertig ist, kommen keine Bloecke."""
        alt_rate = self.rate
        self._schliessen("Mikros haben gewechselt", abos_wecken=False)
        try:
            _portaudio_neu(erzwingen=True)
            self._oeffnen()
            self.fehler = None
            self.laeuft = True
            self._letzter_block = time.monotonic()
            if self.rate != alt_rate:
                for q in self.abos:
                    q.put(_WEG)       # andere Rate: Abonnenten muessen neu anfangen
        except Exception as fehler:
            self.name = None
            self.fehler = "Kein Mikro da" if not mikros else str(fehler)
            for q in self.abos:
                q.put(_WEG)

    def wechsel_nachstellen(self) -> None:
        """Nur fuer den Ablauftest: macht, was beim Ab und wieder Anstecken passiert. Im Testmodus
        bleibt das falsche Mikro, aber alle Zuhoerer bekommen wie beim Abstecken MikroFehler,
        PortAudio wird neu aufgesetzt, und solange das dauert, kommen keine Bloecke (der Takt
        wartet auf self.lock wie beim echten Wechsel)."""
        with self.lock:
            if self.test:
                for q in self.abos:
                    q.put(_WEG)
                _portaudio_neu(erzwingen=True)
            else:
                self._gewechselt(_mikros_jetzt() or [])

    def pruefen(self) -> str | None:
        """Startet das Mikro, falls es nicht laeuft. Gibt den Fehler zurueck oder None."""
        with self.lock:
            try:
                self._starten()
            except MikroFehler:
                pass
            return self.fehler

    def _test_takt(self) -> None:
        """Testmodus: liefert alle 100 ms einen Block, wie ein echtes Mikro.
        Ist nichts eingespielt, kommt leises Rauschen."""
        groesse = self.rate // 10
        start, n = time.perf_counter(), 0
        rauschen = np.random.default_rng(1)
        while True:
            n += 1
            time.sleep(max(0.0, start + n * 0.1 - time.perf_counter()))
            with self._test_lock:
                block, self._test_puffer = self._test_puffer[:groesse], self._test_puffer[groesse:]
            if len(block) < groesse:
                block = np.concatenate([block, np.zeros(groesse - len(block), dtype=np.float32)])
            self._verteilen(block + rauschen.normal(0, 0.0005, groesse).astype(np.float32))

    def abonnieren(self, vorlauf_s: float = 0.0) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self.lock:
            self._starten()
            n = round(vorlauf_s * 10)        # Bloecke sind 100 ms lang
            for block in list(self.zuletzt)[-n:] if n else []:
                q.put(block)
            self.abos.append(q)
        return q

    def abbestellen(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self.abos:
                self.abos.remove(q)

    def einspielen(self, signal: np.ndarray) -> float:
        with self._test_lock:
            self._test_puffer = np.concatenate([self._test_puffer, signal.astype(np.float32)])
            return len(self._test_puffer) / config.SAMPLERATE


_verteiler = _Verteiler()


def abonnieren(vorlauf_s: float = 0.0) -> queue.Queue:
    """Hoert beim Mikro mit. Liefert eine Warteschlange mit Bloecken (float32, Rate aus rate()).
    vorlauf_s: so viel von dem, was kurz vorher kam, ist gleich mit drin (hoechstens 1,2 s)."""
    return _verteiler.abonnieren(vorlauf_s)


def abbestellen(q: queue.Queue) -> None:
    """Hoert nicht mehr mit."""
    _verteiler.abbestellen(q)


def block_holen(q: queue.Queue, timeout: float | None = None):
    """Naechster Block aus einer Warteschlange von abonnieren().
    Wirft MikroFehler, wenn das Mikro weg ist, und queue.Empty nach timeout."""
    block = q.get(timeout=timeout)
    if block is _WEG:
        raise MikroFehler(_verteiler.fehler or "Mikro weg")
    return block


def mikro_name() -> str | None:
    """Name des Mikros, ueber das gerade gehoert wird. None, wenn keins laeuft."""
    if _verteiler.test:
        return "Testmodus (eingespielte Aufnahmen)"
    return _verteiler.name if _verteiler.laeuft else None


def pegel() -> float:
    """9a, neu dazu: Effektivwert des letzten Blocks vom Mikro (0 bis 1, Sprache am Headset meist 0,01 bis 0,2).
    Nur zum Anzeigen, aendert nichts am Hoeren."""
    return _verteiler.pegel if _verteiler.laeuft else 0.0


def mikro_pruefen() -> str | None:
    """Versucht das Mikro zu starten, falls es nicht laeuft.
    Gibt None zurueck, wenn es laeuft, sonst den Grund (z. B. kein Mikro da)."""
    return _verteiler.pruefen()


def rate() -> int:
    """Abtastrate der Bloecke aus abonnieren(). Erst nach dem ersten abonnieren() bekannt."""
    with _verteiler.lock:
        _verteiler._starten()
    return _verteiler.rate


def test_modus() -> None:
    """Statt vom Mikro kommt der Ton aus einspielen(). Muss vor dem ersten Hoeren aufgerufen werden."""
    if _verteiler.laeuft:
        raise RuntimeError("Testmodus muss vor dem ersten Hoeren eingeschaltet werden")
    _verteiler.test = True


def einspielen(signal: np.ndarray) -> float:
    """Nur im Testmodus: spielt 16 kHz Ton (float32, -1 bis 1) ins falsche Mikro.
    Gibt zurueck, wie viele Sekunden jetzt noch anstehen."""
    if not _verteiler.test:
        raise RuntimeError("einspielen geht nur im Testmodus")
    return _verteiler.einspielen(signal)


def aufnehmen(sekunden: float) -> bytes:
    """Nimmt eine feste Zeit lang auf. Gibt 16 kHz Mono PCM (16 Bit) zurueck."""
    q = abonnieren()
    r = rate()
    roh, n = [], 0
    try:
        while n < sekunden * r:
            block = block_holen(q)
            roh.append(block)
            n += len(block)
    finally:
        abbestellen(q)
    mono = _umrechnen(np.concatenate(roh)[:int(sekunden * r)], r, config.SAMPLERATE)
    return (np.clip(mono, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


_VAD_STUECK = 512        # silero erwartet bei 16 kHz genau 512 Werte (32 ms)
_STUECK_S = _VAD_STUECK / config.SAMPLERATE
_VORLAUF_S = 0.3        # so viel vor dem ersten Wort bleibt in der Aufnahme
_NACHLAUF_S = 0.2       # so viel nach dem letzten Wort bleibt drin
_START_STUECKE = 3      # so viele Sprach Stuecke am Stueck (ca. 100 ms), dann gilt es als Reden
_vad = None
_aufnahme_lock = threading.Lock()   # das Sprach Modell hat einen Zustand, darum nur eine Aufnahme gleichzeitig

# Zeitpunkt (time.perf_counter) vom letzten erkannten Wort der letzten Aufnahme.
# Fuer die Zeitmessung "letztes Wort bis erster Ton". Genau auf etwa 0,1 s.
zeit_letztes_wort: float | None = None

# Wird gesetzt, sobald in der laufenden Aufnahme das Reden begonnen hat.
# Damit kann z. B. die Erkennung schon mal die Grafikkarte wecken.
sprache_begonnen = threading.Event()


def _vad_modell():
    """Laedt das Sprach Erkennungsmodell einmal und behaelt es."""
    global _vad
    if _vad is None:
        from silero_vad import load_silero_vad
        _vad = load_silero_vad(onnx=True)
    return _vad


def aufnehmen_bis_stille() -> bytes:
    """Nimmt auf, bis der Sprecher aufhoert. Gibt 16 kHz Mono PCM zurueck.

    Wartet hoechstens WARTEN_AUF_SPRACHE_S auf das erste Wort. Kommt keins,
    gibt es leere bytes zurueck. Nach dem Reden endet die Aufnahme, sobald
    STILLE_MS lang Pause ist.
    """
    return aufnehmen_wenn_gesprochen(config.WARTEN_AUF_SPRACHE_S)


def aufnehmen_wenn_gesprochen(warten_s: float | None, mindest_sprache_s: float = 0.1,
                              stopp: threading.Event | None = None,
                              bei_beginn: Callable[[], None] | None = None,
                              vorlauf_s: float = 0.0,
                              bei_laenge: tuple[float, Callable[[], None]] | None = None,
                              satzende: tuple[float, float, Callable[[bytes], bool]] | None = None) -> bytes:
    """Wartet auf Sprache und nimmt sie auf, bis Pause ist. Gibt 16 kHz Mono PCM zurueck.

    warten_s:          so lange auf das erste Wort warten, None = ohne Grenze
    mindest_sprache_s: erst ab so viel Sprache gilt es als Reden (Husten soll nicht zaehlen)
    stopp:             wird es gesetzt, bevor geredet wurde, kommt leer zurueck
    bei_beginn:        wird aufgerufen, sobald das Reden erkannt ist (z. B. Jarvis still machen)
    vorlauf_s:         so viel von kurz vorher gleich mit pruefen (nach dem Wake Word, damit
                       ein direkt angehaengtes erstes Wort nicht verloren geht)
    bei_laenge:        (Sekunden, Aufruf): wird einmal aufgerufen, sobald nach dem Beginn
                       so viel Sprache zusammengekommen ist
    satzende:          (kurz_s, lang_s, fertig): schlaueres Ende. Nach kurz_s Pause wird
                       fertig(bisherige Aufnahme) gefragt. True: sofort Schluss. Sonst
                       weiter aufnehmen, bis lang_s Pause ist (oder wieder geredet wird,
                       dann wird bei der naechsten Pause wieder gefragt).
                       Ohne satzende: Schluss nach config.STILLE_MS Pause, wie bisher.

    Der Anfang vom Reden bleibt in der Aufnahme, auch wenn er vor dem
    Erkennen lag. Wirft MikroFehler, wenn kein Mikro da ist oder es wegfaellt.
    """
    import torch

    global zeit_letztes_wort
    with _aufnahme_lock:
        zeit_letztes_wort = None
        sprache_begonnen.clear()
        modell = _vad_modell()
        modell.reset_states()

        # Wie viele Sprach Stuecke im Fenster noetig sind. Bei kurzer Mindestzeit
        # am Stueck (wie bisher), bei laengerer mit etwas Luft fuer kurze Pausen zwischen Woertern.
        noetig = max(_START_STUECKE, math.ceil(mindest_sprache_s / _STUECK_S))
        fenster = noetig if noetig == _START_STUECKE else noetig + math.ceil(0.3 / _STUECK_S)
        letzte: deque = deque(maxlen=fenster)

        sr = config.SAMPLERATE
        q = abonnieren(vorlauf_s)
        r = rate()
        roh: deque = deque()                   # Bloecke in Originalrate
        weg = 0                                   # 16 kHz Werte, die vorne schon verworfen sind
        puffer = np.zeros(0, dtype=np.float32)    # 16 kHz Reste, die noch kein ganzes Stueck sind
        pos = 0                                   # wie viele 16 kHz Werte schon geprueft sind
        start = None                              # Position vom ersten Wort (16 kHz)
        letzte_sprache = 0                        # Position vom letzten Wort (16 kHz)
        sprach_stuecke = 0                        # Sprach Stuecke seit dem Beginn
        laenge_noetig = math.ceil(bei_laenge[0] / _STUECK_S) if bei_laenge else None
        gefragt_bei = None                        # bei welcher Pause satzende schon gefragt wurde

        def ausschnitt() -> bytes:
            alles = _umrechnen(np.concatenate(list(roh)), r, sr)
            von = max(0, start - weg - int(_VORLAUF_S * sr))
            bis = min(len(alles), letzte_sprache - weg + int(_NACHLAUF_S * sr))
            return (np.clip(alles[von:bis], -1.0, 1.0) * 32767).astype(np.int16).tobytes()

        try:
            while True:
                try:
                    block = block_holen(q, timeout=0.2)
                except queue.Empty:
                    block = None
                if block is not None:
                    roh.append(block)
                    # Fuer die Pruefung reicht grobes Umrechnen pro Block,
                    # die saubere Fassung entsteht am Ende aus allem zusammen.
                    puffer = np.concatenate([puffer, _umrechnen(block, r, sr)])
                    while len(puffer) >= _VAD_STUECK:
                        stueck, puffer = puffer[:_VAD_STUECK], puffer[_VAD_STUECK:]
                        wahrscheinlich = modell(torch.from_numpy(stueck), sr).item()
                        pos += _VAD_STUECK
                        sprache = wahrscheinlich >= config.SPRACHE_SCHWELLE
                        letzte.append(sprache)
                        if sprache:
                            letzte_sprache = pos
                            zeit_letztes_wort = time.perf_counter()
                        if start is None and sum(letzte) >= noetig and (fenster == noetig or sprache):
                            start = pos - len(letzte) * _VAD_STUECK
                            sprach_stuecke = sum(letzte)
                            sprache_begonnen.set()
                            if bei_beginn is not None:
                                bei_beginn()
                        elif start is not None and sprache:
                            sprach_stuecke += 1
                        if laenge_noetig is not None and start is not None and sprach_stuecke >= laenge_noetig:
                            laenge_noetig = None
                            bei_laenge[1]()

                if start is None:
                    if stopp is not None and stopp.is_set():
                        return b""
                    if warten_s is not None and pos >= warten_s * sr:
                        return b""
                    # Solange niemand redet, nur die letzten 2 s behalten
                    while len(roh) > 20:
                        weg += round(len(roh.popleft()) * sr / r)
                elif satzende is None:
                    if (pos - letzte_sprache) * 1000 / sr >= config.STILLE_MS:
                        break
                else:
                    pause_s = (pos - letzte_sprache) / sr
                    if pause_s >= satzende[1]:
                        break
                    if pause_s >= satzende[0] and gefragt_bei != letzte_sprache:
                        gefragt_bei = letzte_sprache
                        pcm = ausschnitt()
                        if satzende[2](pcm):
                            return pcm
                if start is not None and (pos - start) >= config.MAX_AUFNAHME_S * sr:
                    break
        finally:
            abbestellen(q)

        return ausschnitt()
