"""Einmalig (6i): Bestehende Eintraege im Gedaechtnis und in den Notizen bekommen ein Datum.

Jeder Stichpunkt ohne Datum bekommt "(Stand: JJJJ-MM-TT)" mit dem Datum der letzten Aenderung seiner
Datei. Die Uebersicht bleibt, wie sie ist (sie beschreibt Dateien, keine Eintraege). Das Aenderungsdatum
der Dateien bleibt erhalten, damit Jarvis danach nicht meint, Oliver habe sie im Editor geaendert.

  .\\.venv\\Scripts\\python.exe -m scripts.gedaechtnis_datum            zeigt nur, was sich aendern wuerde
  .\\.venv\\Scripts\\python.exe -m scripts.gedaechtnis_datum --machen   schreibt es
"""

import os
import re
import sys
from datetime import datetime
from pathlib import Path

from backend import config

_STICHPUNKT = re.compile(r"^\s*[-*] ")
_HAT_DATUM = re.compile(r"\(Stand: \d{4}-\d{2}-\d{2}\)\s*$")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    machen = "--machen" in sys.argv
    for basis in (Path(config.GEDAECHTNIS_ORDNER), Path(config.NOTIZEN_ORDNER)):
        for datei in sorted(basis.rglob("*.md")):
            if datei.name == "uebersicht.md":
                continue
            stand = os.stat(datei)
            datum = datetime.fromtimestamp(stand.st_mtime).strftime("%Y-%m-%d")
            zeilen = datei.read_text(encoding="utf-8").splitlines()
            neu = [z.rstrip() + f" (Stand: {datum})" if _STICHPUNKT.match(z) and not _HAT_DATUM.search(z) else z
                   for z in zeilen]
            if neu == zeilen:
                continue
            for alt, n in zip(zeilen, neu):
                if alt != n:
                    print(f"{datei.relative_to(basis.parent)}: {n}")
            if machen:
                datei.write_text("\n".join(neu) + "\n", encoding="utf-8")
                os.utime(datei, (stand.st_atime, stand.st_mtime))
    print("geschrieben" if machen else "nur angezeigt, mit --machen schreiben")


if __name__ == "__main__":
    main()
