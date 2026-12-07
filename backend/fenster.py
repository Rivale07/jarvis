"""Fenster und Anzeige (6k aus main.py): Nachrichten an alle offenen Fenster, Zustand anzeigen
(Tray und Fenster), Ereignisse, und Hilfen, um aus anderen Faeden etwas im Hauptfaden zu starten.
Der Zustand selbst lebt in backend/ablauf.py."""

import asyncio
import json
import time

from backend import ablauf, protokoll, tray

loop: asyncio.AbstractEventLoop | None = None    # der Hauptfaden, gesetzt von main.dienst
verbunden = []               # offene Fenster
_aufgaben = set()            # laufende Aufgaben festhalten, sonst raeumt Python sie weg


async def senden(typ: str, **daten) -> None:
    """Schickt eine Nachricht an alle offenen Fenster."""
    nachricht = json.dumps({"typ": typ, **daten})
    for ws in list(verbunden):
        try:
            await ws.send(nachricht)
        except Exception:
            pass


async def zustand_zeigen(zustand: str, text: str, **daten) -> None:
    """Tray und Fenster bekommen den Zustand (immer im Hauptfaden)."""
    tray.zustand(zustand, text)
    await senden("zustand", zustand=zustand, text=text, **daten)
    await senden("status", text=text)


async def zustand(zustand: str, grund: str, text: str | None = None, **daten) -> None:
    """Wechselt den zentralen Zustand (backend/ablauf.py) und zeigt ihn. text ersetzt den
    Standardtext. daten gehen mit ans Fenster (z. B. sekunden beim Zuhoeren auf Folgefragen)."""
    await zustand_zeigen(zustand, ablauf.wechseln(zustand, grund, text), **daten)


def zustand_aus_faden(zustand: str, grund: str, text: str | None = None,
                      nur_aus: set[str] | None = None) -> None:
    """Wie zustand, aus einem anderen Faden (Antwort, Stimme): Der Zustand wechselt sofort, nur das
    Anzeigen geschieht im Hauptfaden. Vorher wechselte auch der Zustand erst dort (6k).
    nur_aus: siehe ablauf.wechseln."""
    text = ablauf.wechseln(zustand, grund, text, nur_aus)
    if text is not None:
        aus_faden(zustand_zeigen(zustand, text))


_EREIGNIS_WER = {"ausloeser": "Ohr", "unterbrechen": "Ohr", "ignoriert": "Ohr", "mikro": "Ohr",
                 "nur_jarvis": "Ohr", "verworfen": "Ohr", "fortsetzung": "Code", "gehirn": "Code",
                 "suche": "Gehirn", "ruhe": "Gehirn", "merken": "Gehirn", "gedaechtnis": "Schreiber"}


async def ereignis(art: str, text: str, wer: str | None = None, **daten) -> None:
    """Meldet ein einzelnes Ereignis ans Fenster, z. B. "Wake Word erkannt". Kommt auch ins Ablaufprotokoll.

    Allgemein gehalten: Spaeter kommen hier auch die Ereignisse von Werkzeugen
    an (art "werkzeug"), ohne dass das Fenster umgebaut werden muss.
    wer: fuers Protokoll (z. B. "Haiku"), sonst nach der Art.
    """
    protokoll.eintrag(wer or _EREIGNIS_WER.get(art, "Code"), text)
    await senden("ereignis", art=art, text=text, zeit=time.strftime("%H:%M:%S"), **daten)


def aus_faden(coro) -> None:
    """Startet eine Aufgabe im Haupt Faden, aus einem anderen Faden heraus."""
    asyncio.run_coroutine_threadsafe(coro, loop)


def aufgabe(coro) -> None:
    """Startet eine Aufgabe im Haupt Faden (von dort aus) und haelt sie fest."""
    neu = asyncio.create_task(coro)
    _aufgaben.add(neu)
    neu.add_done_callback(_aufgaben.discard)
