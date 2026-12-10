# Jarvis

Eigener Sprachassistent für Windows. Claude Code ist das Gehirn, Sprache rein und raus läuft komplett lokal.

## Stand

Siehe [docs/plan.md](docs/plan.md). Dort steht, welcher Schritt fertig ist.

## Aufbau

    Mikro -> Sprechende erkennen -> Sprache zu Text -> Claude -> Text zu Sprache
                                          |
                                     Fenster (ui/)

| Ordner | Aufgabe |
|---|---|
| `backend/audio` | Mikro aufnehmen, Ende vom Reden erkennen |
| `backend/stt` | Sprache zu Text, lokal |
| `backend/brain` | Claude Prozess und Modellwahl: Haiku für Kleinkram, Sonnet für Denkaufgaben (`wahl.py`), ein gemeinsames Gespräch |
| `backend/tts` | Text zu Sprache, lokal |
| `backend/wakeword` | hört dauernd auf "Hey Jarvis" |
| `ui` | Die App: Hologramm, Text zur Stimme, Leiste, Einstellungen (läuft in `backend/app.py`, pywebview) |
| `privat` | Memory und Persona, nicht im Repo |

## Starten

    py -3.12 -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m backend.main

Voraussetzung: Python 3.12, Claude Code installiert und eingeloggt (`claude` im Terminal).

Läuft Jarvis schon, startet kein zweiter. Ein Start von Hand zeigt dann nur die App.

## Autostart

Jarvis startet beim Anmelden an Windows von selbst: ohne Konsolenfenster und ohne Browser Tab.
Die App zeigt und versteckt man mit einem Klick aufs Symbol unten rechts neben der Uhr oder mit Win+Shift+J (Startansicht einstellbar). Meldungen stehen in `data\logs\jarvis.log`.

Einschalten (im Projektordner, in PowerShell):

    powershell -ExecutionPolicy Bypass -File scripts\autostart_an.ps1

Ausschalten:

    powershell -ExecutionPolicy Bypass -File scripts\autostart_aus.ps1

Das legt nur eine Verknüpfung `Jarvis.lnk` im Autostart Ordner an
(`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`) oder löscht sie wieder. Sonst wird nichts verändert.
Von Hand geht es auch: `Win + R`, `shell:startup` eingeben, `Jarvis.lnk` löschen.

## Desktop Verknüpfung

    powershell -ExecutionPolicy Bypass -File scripts\desktop_verknuepfung.ps1

Legt `Jarvis.lnk` auf dem Desktop an. Klick: Läuft Jarvis nicht, startet er ohne Konsolenfenster. Läuft er schon, zeigt er nur die App.
Lässt sich an die Taskleiste anheften. Entfernen: die Verknüpfung löschen.
Oliver hat sie am 2026-12-06 absichtlich gelöscht. Claude legt sie nicht neu an, nur Oliver selbst, wenn er sie wieder will.

Ohne Mikro (zum Beispiel Headset beim Anmelden noch nicht bereit) zeigen Fenster und Tray "Kein Mikro". Jarvis versucht es alle 3 s neu und läuft weiter, sobald es da ist.

## Ablauftest

    .\.venv\Scripts\python.exe -m scripts.ablauf_test

Spielt Jarvis Gespräche vor, ohne Mikro, und prüft die Abläufe (Wake Word, Unterbrechen, Stoppwort, Folgefrage, Pause).
Das Ergebnis steht danach unten in `docs/testliste.md`.

## Regeln

1. Nichts Privates ins Repo. Keys in `.env`, Persönliches in `privat/`.
2. Jeder Baustein hat eine feste Funktion nach aussen. Was dahinter läuft, steht in `backend/config.py`.
3. Ein Schritt ist fertig, wenn er getestet und committet ist. Erst dann kommt der nächste.
