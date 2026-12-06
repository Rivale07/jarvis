"""Probelauf fuer Schritt 3: Saetze schneiden und ein ganzer Durchgang mit getipptem Text.

Start aus dem Projektordner:  .\\.venv\\Scripts\\python.exe -m scripts.vorlesen_probe
Spricht ueber das Headset. Braucht einen freien Port 8799.
"""

import asyncio
import json
import webbrowser

from websockets.asyncio.client import connect

from backend import config, main
from backend.vorlesen import SatzSammler


def saetze_pruefen() -> None:
    text = ("Am 22. November ist es z. B. kalt. Es ist 22.45 Uhr! Wirklich? "
            "Ja, ca. acht Grad, bzw. etwas weniger. Ende ohne Punkt")
    sammler = SatzSammler()
    saetze = []
    for i in range(0, len(text), 7):          # in kleinen Stuecken wie von Claude
        saetze += sammler.dazu(text[i:i + 7])
    saetze += sammler.rest()
    for s in saetze:
        print("  Satz:", s)


async def durchgang() -> None:
    webbrowser.open = lambda url: None
    config.WS_PORT = 8799
    server = asyncio.create_task(main._starten())
    await asyncio.sleep(12)
    async with connect("ws://127.0.0.1:8799") as ws:
        await ws.recv()
        for frage in ["Wie spät ist es?", "Gib mir in zwei Sätzen einen Tipp für besseren Schlaf."]:
            await ws.send(json.dumps({"typ": "text", "text": frage}))
            antwort = ""
            while True:
                d = json.loads(await asyncio.wait_for(ws.recv(), 90))
                if d["typ"] == "antwort_stueck":
                    antwort += d["text"]
                elif d["typ"] == "zeiten":
                    print(f"  {frage} -> {antwort}\n     Zeiten: {d}")
                elif d["typ"] == "fehler":
                    print("  FEHLER", d["text"])
                elif d["typ"] == "status" and d["text"] == "Bereit.":
                    break
    server.cancel()


if __name__ == "__main__":
    print("Saetze schneiden:")
    saetze_pruefen()
    print("Durchgang:")
    asyncio.run(durchgang())
