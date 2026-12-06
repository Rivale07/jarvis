"""Stimme mit Piper (Thorsten), laeuft auf dem Prozessor."""

import threading

import numpy as np
import sounddevice as sd

from backend import config

_stimme = None


def laden() -> None:
    """Laedt die Stimme einmal und waermt sie auf."""
    global _stimme
    if _stimme is not None:
        return
    from piper import PiperVoice
    _stimme = PiperVoice.load(str(config.TTS_STIMME))
    erzeugen("Hallo.")


def erzeugen(satz: str) -> tuple[np.ndarray, int]:
    """Macht aus einem Satz Ton. Gibt (Werte als int16, Abtastrate) zurueck."""
    laden()
    teile, rate = [], 22050
    for stueck in _stimme.synthesize(satz):
        teile.append(stueck.audio_int16_array)
        rate = stueck.sample_rate
    if not teile:
        return np.zeros(0, dtype=np.int16), rate
    return np.concatenate(teile), rate


def abspielen(ton: np.ndarray, rate: int) -> None:
    """Spielt fertigen Ton ueber das Standardgeraet (Headset) ab. Blockiert."""
    global _stumm_stopp
    if not len(ton):
        return
    if config.AUSGABE_STUMM:
        # Testmodus: so lange warten, wie der Ton dauern wuerde, aber nichts abspielen.
        # Die Sperre wie beim echten Abspielen, damit der Ablauftest das Mikro Neuaufsetzen echt prueft.
        from backend import audio
        with audio.wiedergabe_sperre():
            _stumm_stopp = threading.Event()
            _stumm_stopp.wait(len(ton) / rate)
        return
    spielen_echt(ton, rate)


_aktuell: threading.Event | None = None     # Abbruch Signal der laufenden Wiedergabe
_aktuell_lock = threading.Lock()


def spielen_echt(ton: np.ndarray, rate: int) -> None:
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
