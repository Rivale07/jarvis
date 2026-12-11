# Jarvis, Regeln fürs Entwickeln

Diese Datei liest Claude Code, wenn es an diesem Repo arbeitet. Die Persona von Jarvis selbst liegt in `privat/persona.md`.

## Projekt
Sprachassistent für Windows 11. Python 3.12 Backend, HTML/JS Oberfläche über WebSocket.
Gehirn: Claude Code Headless über das Abo. Sprache: nur lokal, keine Cloud Dienste. Ausgabe über Headset.

## Regeln
- Immer zuerst `docs/plan.md` lesen. Nur am aktuellen Schritt arbeiten, nichts vorbauen.
- Die Funktionen in `backend/*/__init__.py` sind die festen Schnittstellen. Signatur nicht ändern ohne Rückfrage.
- Welches Modell läuft, steht nur in `backend/config.py`.
- Keine Keys, keine persönlichen Daten in den Code. `privat/persona.md` und `.env` nicht anfassen. `privat/gedaechtnis/` und `privat/notizen/` schreibt nur der Gedächtnis-Schreiber von Jarvis.
- Kommentare und Doku auf Deutsch, ohne scharfes S.
- Neue Entscheidung getroffen: Eintrag in `docs/entscheidungen.md`.

## Arbeitsweise
- git (seit 2026-12-06, auf Olivers Wunsch): Claude Code bedient git selbst, Oliver nie. Programm: `werkzeuge_extern\git\cmd\git.exe` (tragbar, nicht im Repo). Einstellungen nur mit `--local`, nie `--global`. Ein Commit pro abgeschlossenem Punkt, sobald er fertig ist, nicht gesammelt (Oliver will einzelne Änderungen zurückdrehen können, ab 2026-12-06). Nachricht auf Deutsch und verständlich. Vor jedem Commit prüfen, dass nichts aus `privat\`, keine Logs und keine Zugangsdaten dabei sind. GitHub: privates Repository "jarvis".
- Testregel (seit 9b, Details in `docs/entscheidungen.md`): `scripts/ablauf_test.py --stufe a` (Mechanik mit dem Testgehirn, ohne Claude) nach Änderungen mit den betroffenen Fällen und am Rundenende komplett. `--stufe b` (Grundfälle echt) am Rundenende. `--stufe c --gruppe ...` (Modellverhalten) nur bei Änderung an Systemprompt, Persona, Gehirn-Wahl oder Gedächtnis-Schreiber, nur die betroffene Gruppe; Wiederholungen nur dort.
- In kleinen Schritten arbeiten. Nach jedem Schritt stoppen.
- Nach jedem Schritt eine kurze Zusammenfassung in einfachem Deutsch, ohne Fachbegriffe:
  1. was gemacht wurde
  2. was Oliver jetzt testen soll und wie genau
  3. was als nächstes kommt
- Nichts installieren oder bauen, was nicht im aktuellen Schritt von `docs/plan.md` steht, ohne vorher zu fragen.
- Nichts ausserhalb von `D:\Jarvis` anlegen, ändern oder löschen, ohne vorher zu fragen. Das gilt auch für Konsolenbefehle, Installationen und Downloads. Ausnahmen, ohne Rückfrage erlaubt:
  - das `.venv` und die Cache Ordner auf D, die schon eingerichtet sind
  - der eigene Ordner von Claude Code, `%USERPROFILE%\.claude`, für Gedächtnis und Pläne

  Alles andere ausserhalb von `D:\Jarvis` weiterhin nur mit Rückfrage.

## Ziel für die Sprache
- Von 20 normalen Sätzen werden 19 richtig erkannt. Richtig heisst: die Bedeutung stimmt, auch wenn einzelne Wörter abweichen.
