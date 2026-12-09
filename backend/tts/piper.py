"""Stimme mit Piper (Thorsten), laeuft auf dem Prozessor."""

import threading
import time

import numpy as np
import sounddevice as sd

from backend import config

_stimme = None
_tempo = 1.0             # 9a, Einstellung: 1.0 wie das Modell, 1.2 schneller
_lautstaerke = 1.0       # 9a, Einstellung: 0.1 bis 1.0


def laden() -> None:
    """Laedt die Stimme einmal und waermt sie auf.

    9a: mit Lautzeiten (include_alignments). Piper fuegt dafuer beim Laden im Speicher eine Ausgabe ins
    Modell ein (braucht das Paket onnx), die Datei bleibt unveraendert. So kommt zu jedem Laut, wie viele
    Abtastwerte er dauert, also echte Zeiten pro Wort fuer die Anzeige."""
    global _stimme
    if _stimme is not None:
        return
    from piper import PiperVoice
    _stimme = PiperVoice.load(str(config.TTS_STIMME), include_alignments=True)
    erzeugen("Hallo.")


def einstellen(tempo: float | None = None, lautstaerke: float | None = None) -> None:
    global _tempo, _lautstaerke
    if tempo:
        _tempo = float(tempo)
    if lautstaerke:
        _lautstaerke = float(lautstaerke)


def _einstellung():
    from piper import SynthesisConfig
    basis = _stimme.config.length_scale or 1.0
    return SynthesisConfig(length_scale=basis / _tempo, volume=_lautstaerke)


def erzeugen(satz: str) -> tuple[np.ndarray, int]:
    """Macht aus einem Satz Ton. Gibt (Werte als int16, Abtastrate) zurueck."""
    ton, rate, _ = erzeugen_mit_zeiten(satz)
    return ton, rate


def erzeugen_mit_zeiten(satz: str) -> tuple[np.ndarray, int, list[float] | None]:
    """Wie erzeugen, dazu der Beginn jedes gesprochenen Wortes in Sekunden (aus den Lautzeiten von Piper).
    Ein Wort ist hier, was Piper zwischen zwei Leerzeichen spricht: "1952" sind vier Woerter. None, wenn
    Piper keine Zeiten liefern konnte."""
    laden()
    teile, rate, starts, versatz, ok = [], 22050, [], 0, True
    for stueck in _stimme.synthesize(satz, syn_config=_einstellung(), include_alignments=True):
        teile.append(stueck.audio_int16_array)
        rate = stueck.sample_rate
        if stueck.phoneme_alignments is None:
            ok = False
        elif ok:
            pos, im_wort = versatz, False
            for laut in stueck.phoneme_alignments:
                if laut.phoneme == " ":
                    im_wort = False
                elif laut.phoneme not in _KEIN_WORT and not im_wort:
                    im_wort = True
                    starts.append(pos / rate)
                pos += laut.num_samples
        versatz += len(stueck.audio_int16_array)
    if not teile:
        return np.zeros(0, dtype=np.int16), rate, []
    return np.concatenate(teile), rate, (starts if ok else None)


def woerter_zaehlen(text: str) -> int:
    """Wie viele Woerter Piper aus diesem Text spricht ("1952" ergibt 4). Nur Laute, kein Ton, schnell."""
    laden()
    if not text.strip():
        return 0
    n = 0
    for laute in _stimme.phonemize(text):
        n += len([w for w in "".join(laute).split(" ") if any(z not in _KEIN_WORT for z in w)])
    return n


_KEIN_WORT = set("^$_.,;:!?-—–…\"'()")    # Laute, mit denen kein Wort beginnt (Satzzeichen, Anfang, Ende)


def abspielen(ton: np.ndarray, rate: int, beim_start=None) -> None:
    """Spielt fertigen Ton ueber das Standardgeraet (Headset) ab. Blockiert.
    beim_start(zeit): 9a, wird aufgerufen, sobald der Ton laeuft, mit dem Zeitpunkt (time.time()), an dem
    er wirklich zu hoeren ist (mit der Verzoegerung der Ausgabe). Fuer die Woerter in der App."""
    global _stumm_stopp
    if not len(ton):
        return
    if config.AUSGABE_STUMM:
        # Testmodus: so lange warten, wie der Ton dauern wuerde, aber nichts abspielen.
        # Die Sperre wie beim echten Abspielen, damit der Ablauftest das Mikro Neuaufsetzen echt prueft.
        from backend import audio
        with audio.wiedergabe_sperre():
            _stumm_stopp = threading.Event()
            if beim_start is not None:
                beim_start(time.time())
            _stumm_stopp.wait(len(ton) / rate)
        return
    spielen_echt(ton, rate, beim_start)


_aktuell: threading.Event | None = None     # Abbruch Signal der laufenden Wiedergabe
_aktuell_lock = threading.Lock()


def spielen_echt(ton: np.ndarray, rate: int, beim_start=None) -> None:
    """Spielt wirklich ueber die Soundkarte ab. Blockiert. Der Ablauftest ruft das direkt auf.

    Absturz 2026-12-01 (Zugriff auf ungueltigen Speicher in Pa_StopStream): Bisher stoppte
    sd.stop() aus einem anderen Faden, waehrend der Strom gerade von selbst endete. Jetzt
    beendet sich jeder Strom selbst: Stoppen setzt nur ein Signal, der Rueckruf bricht ab.
    Oeffnen und Schliessen passiert nur hier, in diesem Faden. Und nie gleichzeitig mit dem
    Neuaufsetzen von PortAudio beim Mikro Wechsel (WIEDERGABE_LOCK).
    """
    global _aktuell
    from backend import audio
    daten = np.ascontiguousarray(ton, dtype=np.int16).reshape(-1, 1)
    abbruch, fertig = threading.Event(), threading.Event()
    pos = [0]

    def rueckruf(aus, frames, _zeit, _status):
        if abbruch.is_set():
            raise sd.CallbackAbort
        stueck = daten[pos[0]:pos[0] + frames]
        aus[:len(stueck)] = stueck
        pos[0] += len(stueck)
        if len(stueck) < frames:
            aus[len(stueck):] = 0
            raise sd.CallbackStop       # Rest wird noch ausgespielt, dann ist der Strom fertig

    with audio.wiedergabe_sperre():
        with _aktuell_lock:
            _aktuell = abbruch
        try:
            with sd.OutputStream(samplerate=rate, channels=1, dtype="int16", callback=rueckruf, latency="low",
                                 finished_callback=fertig.set) as strom:
                if beim_start is not None:
                    try:
                        beim_start(time.time() + float(strom.latency or 0))
                    except Exception as fehler:
                        print(f"Stimme: beim_start fehlgeschlagen ({fehler})")
                # beim Verlassen: stoppen und schliessen, hier im selben Faden. Haengt der Strom
                # (Ausgabe verschwindet mitten im Satz), nicht ewig die Sperre halten.
                if not fertig.wait(len(daten) / rate + 3.0):
                    print("Stimme: Wiedergabe haengt, Satz abgebrochen")
                    strom.abort()
        finally:
            with _aktuell_lock:
                _aktuell = None


def stoppen_echt() -> None:
    """Bricht die laufende Wiedergabe ab, ohne PortAudio aus diesem Faden anzufassen."""
    with _aktuell_lock:
        if _aktuell is not None:
            _aktuell.set()


_stumm_stopp = threading.Event()


def stoppen() -> None:
    """Bricht das laufende Abspielen sofort ab. abspielen() kehrt dann zurueck."""
    _stumm_stopp.set()
    if not config.AUSGABE_STUMM:
        stoppen_echt()
