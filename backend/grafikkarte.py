"""Wie beschaeftigt die Grafikkarte ist, pro Programm (9b).

Vorher (9a) zaehlte die Spiel Erkennung die ganze Last der Karte (nvidia-smi). Das Hologramm der App braucht
selbst etwa 35 Prozent, lag damit ueber der Grenze von 30 und schaltete sich selbst aus, 10 s spaeter wieder
an, und so weiter (am 2026-12-10 77 Wechsel im Protokoll). Die Spracherkennung benutzte dieselbe Messung fuer
das Wachhalten der Karte und liess es aus demselben Grund aus.

Jetzt zaehlt nur fremde Last: die Leistungsindikatoren von Windows ("GPU Engine", pro Prozess und Art der
Arbeit, wie im Task Manager). Nicht gezaehlt werden Jarvis selbst (Whisper rechnet dort, die Stimme auch) und
alle Programme, die Jarvis gestartet hat (App mit WebView2, Claude, Wetter), dazu der Fensterverwalter von
Windows (dwm.exe), der jedes gezeichnete Bild zusammensetzt, also auch die des Hologramms.

Ein Spiel ist ein einzelnes fremdes Programm ueber der Grenze. Sein Name kommt mit ins Protokoll.
"""

import ctypes
import os
import threading
import time
from ctypes import wintypes

from backend import config

# Nie als Spiel zaehlen: setzt jedes Bild auf dem Bildschirm zusammen, auch die des Hologramms
SYSTEM = {"dwm.exe"}

_PDH_FMT_DOUBLE = 0x00000200
_PDH_MORE_DATA = 0x800007D2
_ZAEHLER = "\\GPU Engine(*)\\Utilization Percentage"


class _Wert(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _Eintrag(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", _Wert)]


class _Prozess(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def prozesse() -> dict[int, tuple[int, str]]:
    """Alle Prozesse: pid -> (Eltern pid, Name der exe). Ueber die Toolhelp Liste von Windows."""
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    schnapp = k.CreateToolhelp32Snapshot(0x2, 0)      # TH32CS_SNAPPROCESS
    ergebnis = {}
    if schnapp in (None, wintypes.HANDLE(-1).value):
        return ergebnis
    try:
        p = _Prozess()
        p.dwSize = ctypes.sizeof(_Prozess)
        ok = k.Process32FirstW(wintypes.HANDLE(schnapp), ctypes.byref(p))
        while ok:
            ergebnis[p.th32ProcessID] = (p.th32ParentProcessID, p.szExeFile)
            ok = k.Process32NextW(wintypes.HANDLE(schnapp), ctypes.byref(p))
    finally:
        k.CloseHandle(wintypes.HANDLE(schnapp))
    return ergebnis


def eigene_pids(liste: dict[int, tuple[int, str]] | None = None, wurzel: int | None = None) -> set[int]:
    """Jarvis und alles, was er gestartet hat (App, WebView2, Claude, Wetter), ueber die Eltern Kette."""
    liste = prozesse() if liste is None else liste
    wurzel = os.getpid() if wurzel is None else wurzel
    eigene, neu = {wurzel}, True
    while neu:
        neu = False
        for pid, (eltern, _) in liste.items():
            if eltern in eigene and pid not in eigene and pid != eltern:
                eigene.add(pid)
                neu = True
    return eigene


class Messung:
    """Haelt eine Abfrage der Leistungsindikatoren offen. Jede Messung liefert den Durchschnitt seit der
    letzten (bei der Spiel Erkennung also ueber 5 s, nicht nur einen Augenblick)."""

    def __init__(self):
        self._pdh = ctypes.windll.pdh
        self._abfrage = wintypes.HANDLE()
        self._zaehler = wintypes.HANDLE()
        self._lock = threading.Lock()
        if self._pdh.PdhOpenQueryW(None, 0, ctypes.byref(self._abfrage)) != 0:
            raise OSError("PdhOpenQuery")
        if self._pdh.PdhAddEnglishCounterW(self._abfrage, _ZAEHLER, 0, ctypes.byref(self._zaehler)) != 0:
            raise OSError("PdhAddEnglishCounter (GPU Engine)")
        self._pdh.PdhCollectQueryData(self._abfrage)

    def pro_prozess(self) -> dict[int, float]:
        """Last pro Prozess in Prozent seit der letzten Messung. Pro Prozess die staerkste Art der Arbeit
        (3D, Rechnen, Video ...), so wie der Task Manager die Spalte GPU zeigt."""
        with self._lock:
            self._pdh.PdhCollectQueryData(self._abfrage)
            groesse, anzahl = wintypes.DWORD(0), wintypes.DWORD(0)
            r = self._pdh.PdhGetFormattedCounterArrayW(self._zaehler, _PDH_FMT_DOUBLE, ctypes.byref(groesse),
                                                       ctypes.byref(anzahl), None)
            if r & 0xFFFFFFFF != _PDH_MORE_DATA or not groesse.value:
                return {}
            puffer = (ctypes.c_byte * groesse.value)()
            r = self._pdh.PdhGetFormattedCounterArrayW(self._zaehler, _PDH_FMT_DOUBLE, ctypes.byref(groesse),
                                                       ctypes.byref(anzahl), puffer)
            if r != 0:
                return {}
            eintraege = ctypes.cast(puffer, ctypes.POINTER(_Eintrag))
            je_art: dict[tuple[int, str], float] = {}
            for i in range(anzahl.value):
                name, wert = eintraege[i].szName or "", eintraege[i].FmtValue.doubleValue
                # pid_10840_luid_0x00000000_0x00012c6b_phys_0_eng_0_engtype_3D
                teile = name.split("_")
                if len(teile) < 2 or teile[0] != "pid" or not teile[1].isdigit():
                    continue
                art = name.rsplit("engtype_", 1)[-1]
                schluessel = (int(teile[1]), art)
                je_art[schluessel] = je_art.get(schluessel, 0.0) + max(0.0, wert)
        last: dict[int, float] = {}
        for (pid, _), w in je_art.items():
            last[pid] = max(last.get(pid, 0.0), w)
        return last


def auswerten(last: dict[int, float], liste: dict[int, tuple[int, str]], eigene: set[int]) -> dict:
    """Teilt die Last in eigene und fremde. Gibt die Werte und das staerkste fremde Programm zurueck."""
    eigen = sum(w for pid, w in last.items() if pid in eigene)
    fremd = {pid: w for pid, w in last.items()
             if pid not in eigene and (liste.get(pid, (0, ""))[1] or "").lower() not in SYSTEM}
    system = sum(w for pid, w in last.items() if pid not in eigene and pid not in fremd)
    staerkstes = max(fremd, key=fremd.get) if fremd else None
    return {"eigen": round(eigen, 1), "system": round(system, 1), "fremd": round(sum(fremd.values()), 1),
            "programm": liste.get(staerkstes, (0, "?"))[1] if staerkstes else None,
            "programm_last": round(fremd[staerkstes], 1) if staerkstes else 0.0}


MIN_ABSTAND_S = 1.0
_messung: Messung | None = None
_messung_lock = threading.Lock()
_letzte: tuple[float, dict] | None = None


def fremde_last(max_alter_s: float = 0.0) -> dict | None:
    """Misst jetzt (oder nimmt eine Messung, die hoechstens max_alter_s alt ist). Gibt auswerten() zurueck,
    None, wenn die Leistungsindikatoren nicht gehen. Die allererste Messung wartet kurz (0,4 s)."""
    global _messung, _letzte
    # Mindestens MIN_ABSTAND_S zwischen zwei Messungen: fragen zwei (Spiel Waechter, Whisper wach halten) kurz
    # hintereinander, misst Windows dazwischen nichts und die Last faellt auf 0 % (gemessen 9b, Probe mit
    # zwei Fragenden: Aussetzer mitten in 100 % Last). Wer zu frueh fragt, bekommt die letzte Messung.
    if _letzte and time.monotonic() - _letzte[0] <= max(max_alter_s, MIN_ABSTAND_S):
        return _letzte[1]
    try:
        with _messung_lock:
            if _messung is None:
                _messung = Messung()
                time.sleep(0.4)
            last = _messung.pro_prozess()
        liste = prozesse()
        ergebnis = auswerten(last, liste, eigene_pids(liste))
    except Exception as fehler:
        print(f"Grafikkarte: Messung pro Programm geht nicht ({fehler})")
        return None
    _letzte = (time.monotonic(), ergebnis)
    return ergebnis


def spiel_laeuft(ergebnis: dict | None) -> bool:
    """Ein einzelnes fremdes Programm braucht mindestens GPU_BESCHAEFTIGT_AB Prozent."""
    return bool(ergebnis) and ergebnis["programm_last"] >= config.GPU_BESCHAEFTIGT_AB


class SpielWaechter:
    """Entscheidet "Spiel erkannt" und "Spiel vorbei" aus aufeinander folgenden Messungen: erst nach zwei
    Messungen in Folge, damit ein kurzer Ausschlag (Fenster oeffnet, Video startet) nichts schaltet."""

    def __init__(self):
        self.spiel = False
        self.programm: str | None = None
        self._hoch = self._tief = 0

    def schritt(self, ergebnis: dict | None) -> tuple[str, str] | None:
        """Gibt ("erkannt", Grund) oder ("vorbei", Grund) bei einem Wechsel zurueck, sonst None."""
        if ergebnis is None:
            return None
        if spiel_laeuft(ergebnis):
            self._hoch, self._tief = self._hoch + 1, 0
        else:
            self._hoch, self._tief = 0, self._tief + 1
        werte = (f"eigene Last {ergebnis['eigen']} % (Jarvis, App, Whisper, Stimme, zählt nicht), "
                 f"fremd gesamt {ergebnis['fremd']} %")
        if not self.spiel and self._hoch >= 2:
            self.spiel, self.programm = True, ergebnis["programm"]
            return "erkannt", (f"{ergebnis['programm']} braucht {ergebnis['programm_last']} % der Grafikkarte "
                               f"(Grenze {config.GPU_BESCHAEFTIGT_AB} %), {werte}")
        if self.spiel and self._tief >= 2:
            alt, self.spiel, self.programm = self.programm, False, None
            return "vorbei", (f"kein fremdes Programm mehr über {config.GPU_BESCHAEFTIGT_AB} % (zuletzt {alt}, jetzt "
                              f"stärkstes {ergebnis['programm'] or 'keins'} mit {ergebnis['programm_last']} %), {werte}")
        return None
