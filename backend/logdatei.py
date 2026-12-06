"""Logdatei fuer Jarvis ohne Konsole (pythonw, Autostart): data/logs/jarvis.log.

Begrenzt: Wird sie groesser als config.LOG_GRENZE_MB, heisst sie ab dann jarvis.log.1
(eine aeltere jarvis.log.1 faellt weg), und jarvis.log faengt neu an.
Gleiche Zeilen direkt hintereinander werden nur einmal geschrieben, danach steht, wie oft
sie noch kamen (am 2026-11-30 standen tausende gleiche Zeilen drin).

Waechter und Jarvis schreiben beide hinein. Darum wird die Datei fuer jede Meldung kurz
geoeffnet und gleich wieder geschlossen, sonst liesse sie sich unter Windows nicht umbenennen.
"""

import os
import threading
from pathlib import Path


class Logdatei:
    """Ersatz fuer sys.stdout und sys.stderr. print() schreibt hier hinein."""

    encoding = "utf-8"

    def __init__(self, pfad: Path, grenze_bytes: int):
        self.pfad = pfad
        self.alt = pfad.with_name(pfad.name + ".1")
        self.grenze = grenze_bytes
        self._rest = ""              # angefangene Zeile ohne Zeilenende
        self._letzte: str | None = None
        self._wiederholt = 0
        self._lock = threading.Lock()
        pfad.parent.mkdir(parents=True, exist_ok=True)

    def write(self, text: str) -> int:
        with self._lock:
            self._rest += text
            *zeilen, self._rest = self._rest.split("\n")
            raus = []
            for zeile in zeilen:
                if zeile.strip() and zeile == self._letzte:
                    self._wiederholt += 1
                    continue
                raus += self._wiederholung()
                raus.append(zeile)
                self._letzte = zeile
            if raus:
                self._schreiben("\n".join(raus) + "\n")
        return len(text)

    def _wiederholung(self) -> list[str]:
        if not self._wiederholt:
            return []
        zeile = f"  (die Zeile davor kam noch {self._wiederholt} mal)"
        self._wiederholt = 0
        return [zeile]

    def _schreiben(self, text: str) -> None:
        try:
            if self.pfad.exists() and self.pfad.stat().st_size + len(text.encode("utf-8")) > self.grenze:
                os.replace(self.pfad, self.alt)
        except OSError:
            pass          # der andere Prozess war schneller oder schreibt gerade, dann beim naechsten Mal
        try:
            with open(self.pfad, "a", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass

    def flush(self) -> None:
        pass

    def isatty(self) -> bool:
        return False
