"""Test der Ansichten (9b, gehoert zu Stufe A): oeffnet die echte App (WebView2) mit einem kleinen falschen
Jarvis, der feste Inhalte schickt, und prueft jede Ansicht und jede Kategorie der Seite bei mehreren
Fenstergroessen (maximiert, halber Bildschirm, kleinste erlaubte, Leiste) und Schriftgroessen (80, 100, 150 %).

Gemeldet wird jedes Element, dessen Inhalt groesser ist als seine Box (Text laeuft heraus oder wird abgeschnitten),
jeder Knopf, dessen Text umbricht, jedes Element, das ein anderes ueberdeckt, und alles, was durchscheint
(die Pruefung selbst steht in ui/app.js, ansichtPruefen). Dazu:
  - Fensterstil: Raender und Andocken moeglich, maximiert genau die Arbeitsflaeche (Taskleiste sichtbar)
  - Schliessen (X) versteckt nur, die App laeuft weiter
  - das Hologramm zeichnet in Ruhe gleich viele Bilder wie in Bewegung, auf der Seite nicht gross
Bilder jeder Ansicht landen in data/test_ansicht/bilder/ (zum Ansehen).

Start:  .\\.venv\\Scripts\\python.exe -m scripts.ansicht_test          alles
        .\\.venv\\Scripts\\python.exe -m scripts.ansicht_test --kurz   nur 100 % Schrift, ohne Bilder (Stufe A)
Gibt 0 zurueck, wenn alles in Ordnung ist.
"""

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from backend import config  # noqa: E402

PORT = 8797
CDP = 9334
ORDNER = WURZEL / "data" / "test_ansicht"
BILDER = ORDNER / "bilder"

LANG = ("Das ist eine lange Antwort, damit man sieht, wie mehrere Zeilen umbrechen. " * 4).strip()
LEISE_MD = """Hier eine **Übersicht** mit einer Liste:

- erster Punkt mit etwas mehr Text, der auch umbrechen darf
- zweiter Punkt
- ein Wort, das sehr lang ist: Donaudampfschifffahrtsgesellschaftskapitänsmütze

Und ein Codeblock:

```
def hallo(name):
    return f"Hallo {name}, das ist eine Zeile, die ziemlich lang ist und rollen muss, statt herauszulaufen"
```

Ein Link: [SRF](https://www.srf.ch/news) und `inline code`."""


def _woerter(text: str, start: float) -> dict:
    w = text.split()
    return {"woerter": [{"w": x, "t": i * 0.05} for i, x in enumerate(w)], "start": start, "pegel": []}


class FalscherJarvis:
    """Beantwortet die Fragen der App wie Jarvis und schickt feste Inhalte."""

    def __init__(self):
        from backend import app_dienst, einstellungen
        config.EINSTELLUNGEN_DATEI = ORDNER / "einstellungen.json"
        config.EINSTELLUNGEN_DATEI.unlink(missing_ok=True)
        einstellungen.laden()
        self.einstellungen = app_dienst._einstellungen_daten
        self.app_ws = None
        self.anzeige: list = []
        self.sichtbar = None

    async def verbindung(self, ws):
        try:
            async for roh in ws:
                d = json.loads(roh)
                typ = d.get("typ")
                if typ == "hallo" and d.get("rolle") == "app":
                    self.app_ws = ws
                    await ws.send(json.dumps({"typ": "einstellungen", **self.einstellungen()}))
                    await ws.send(json.dumps({"typ": "app", "befehl": "zeigen", "ansicht": "gross"}))
                    continue
                if typ == "sichtbar":
                    self.sichtbar = bool(d.get("an"))
                elif typ == "einstellungen":
                    if ws not in self.anzeige:
                        self.anzeige.append(ws)
                        await self.inhalt(ws)
                    await ws.send(json.dumps({"typ": "einstellungen", **self.einstellungen()}))
                elif typ == "einstellung":
                    from backend import einstellungen
                    ok, meldung = einstellungen.setzen(d["schluessel"], d["wert"])
                    await ws.send(json.dumps({"typ": "einstellung_ok", "schluessel": d["schluessel"], "ok": ok,
                                              "meldung": meldung}))
                    await ws.send(json.dumps({"typ": "einstellungen", **self.einstellungen()}))
                elif typ == "editor_liste":
                    await ws.send(json.dumps({"typ": "editor_liste", "dateien": [
                        {"pfad": "persona.md", "art": "persona"},
                        {"pfad": "gedaechtnis/ich.md", "art": "gedaechtnis"},
                        {"pfad": "gedaechtnis/projekte/ein-sehr-langer-dateiname-fuer-den-test.md", "art": "gedaechtnis"},
                        {"pfad": "notizen/ideen.md", "art": "notizen"}]}))
                elif typ == "editor_lesen":
                    await ws.send(json.dumps({"typ": "editor_datei", "pfad": d["pfad"], "gesperrt": False,
                                              "text": "# Ich\n\n- Lieblingsessen: Lasagne\n- " + LANG + "\n"}))
                elif typ == "claude_status":
                    await ws.send(json.dumps({"typ": "claude_status", "art": "limit", "wann": "17 Uhr",
                                              "text": "Limit bei Claude erreicht. Wieder frei ab 17 Uhr.",
                                              "anleitung": "", "bald": None}))
        except Exception as e:
            if "1000" not in str(e) and "1001" not in str(e) and "no close frame" not in str(e):
                print(f"Falscher Jarvis: {e!r}")

    async def inhalt(self, ws):
        """Ein Gespraech mit allem, was es gibt: Verlauf, gesprochene und leise Antwort, Chips, Quellen,
        Gemerkt, abgebrochen, Zeiten, Ereignisse fuer das Log."""
        jetzt = time.time()
        nachrichten = [
            {"typ": "zustand", "zustand": "wartet", "text": "Bereit."},
            {"typ": "mikro", "name": "Kopfhörer (Logitech PRO X Wireless Gaming Headset) mit langem Namen"},
            {"typ": "erkannt", "text": "Was ist die Hauptstadt von Frankreich?", "sekunden": 0.4},
            {"typ": "antwort_start", "gehirn": "Haiku", "grund": "schnell", "leise": False, "nr": 1},
            {"typ": "satz", "nr": 0, "text": "Paris.", **_woerter("Paris.", jetzt)},
            {"typ": "zeiten", "pause": 0.3, "erkennen": 0.4, "claude": 0.9, "satz": 0.1, "stimme": 0.2, "gesamt": 1.6,
             "suchen": [], "abgabe": None, "nach_werkzeug": None},
            {"typ": "zustand", "zustand": "wartet", "text": "Bereit."},
            {"typ": "erkannt", "text": "Erzähl mir ausführlich die Geschichte von Rom und noch viel mehr dazu, bitte.",
             "sekunden": 0.6},
            {"typ": "antwort_start", "gehirn": "Sonnet", "grund": "gründlich", "leise": False, "nr": 2},
            {"typ": "ereignis", "art": "suche", "text": "Sucht im Netz: Geschichte Rom", "werkzeug": "netz", "zeit": "22:04:01"},
            {"typ": "ereignis", "art": "suche", "text": "Liest im Netz: de.wikipedia.org", "werkzeug": "seite", "zeit": "22:04:03"},
            {"typ": "quelle", "url": "https://de.wikipedia.org/wiki/R%C3%B6mische_Geschichte",
             "titel": "de.wikipedia.org · Römische Geschichte"},
            {"typ": "quelle", "url": "https://www.srf.ch/wissen/geschichte/ein-sehr-langer-pfad-mit-vielen-woertern-drin",
             "titel": "srf.ch · ein sehr langer pfad mit vielen woertern drin"},
            {"typ": "satz", "nr": 0, "text": LANG, **_woerter(LANG, jetzt)},
            {"typ": "antwort_unterbrochen", "text": LANG, "angezeigt": LANG, "satz_nr": 1, "woerter": 0,
             "rest": "Und dann kam noch der Rest, der nicht mehr gesagt wurde."},
            {"typ": "zustand", "zustand": "wartet", "text": "Bereit."},
            {"typ": "gemerkt", "id": "test1", "zeit": "22:05", "wer": "Schreiber", "nr": 2, "rueckgaengig": False,
             "letzte": True, "dateien": [{"pfad": "gedaechtnis/ich.md", "art": "geändert",
                                          "vorher": "# Ich\n\n- Lieblingsessen: Pizza\n- Wohnt in St. Gallen\n",
                                          "nachher": "# Ich\n\n- Lieblingsessen: Lasagne\n- Wohnt in St. Gallen\n- " + LANG + "\n"}]},
            {"typ": "erkannt", "text": "Zeig mir eine Liste und Code.", "sekunden": 0.0},
            {"typ": "antwort_start", "gehirn": "Opus", "grund": "getippt", "leise": True, "nr": 3},
            {"typ": "antwort_stueck", "text": LEISE_MD},
            {"typ": "zeiten", "pause": None, "erkennen": None, "claude": 2.4, "satz": None, "stimme": None, "gesamt": None,
             "suchen": [], "abgabe": None, "nach_werkzeug": None},
            {"typ": "zustand", "zustand": "wartet", "text": "Bereit."},
        ]
        for i in range(40):
            nachrichten.append({"typ": "ereignis", "art": "info", "zeit": f"22:{i:02d}:00",
                                "text": f"Ereignis {i}: " + ("ein langer Eintrag, der umbrechen muss und eingerückt weiterläuft. " * (1 + i % 3))})
        for n in nachrichten:
            await ws.send(json.dumps(n))
            await asyncio.sleep(0.01)


class Cdp:
    """Minimale Verbindung zu den Entwicklerwerkzeugen von WebView2 (nur Runtime.evaluate und Bilder)."""

    def __init__(self):
        from websockets.sync.client import connect
        ziel, zuletzt = None, None
        for _ in range(60):
            try:
                seiten = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{CDP}/json", timeout=2).read())
                zuletzt = [s.get("url") for s in seiten]
                ziel = next((s for s in seiten if s.get("type") == "page" and "index.html" in s.get("url", "")), None)
                if ziel:
                    break
            except Exception as e:
                zuletzt = e
            time.sleep(0.5)
        if not ziel:
            raise RuntimeError(f"App nicht erreichbar (Debug Port): {zuletzt}")
        self.ws = connect(ziel["webSocketDebuggerUrl"], max_size=None).__enter__()
        self.nr = 0

    def rufen(self, methode: str, **params):
        self.nr += 1
        self.ws.send(json.dumps({"id": self.nr, "method": methode, "params": params}))
        while True:
            d = json.loads(self.ws.recv(timeout=60))      # haengt die App, bricht der Test ab statt zu warten
            if d.get("id") == self.nr:
                if "error" in d:
                    raise RuntimeError(d["error"])
                return d.get("result", {})

    def js(self, code: str, warten: bool = True):
        r = self.rufen("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=warten)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"JS Fehler: {r['exceptionDetails'].get('text')} {r['exceptionDetails'].get('exception', {}).get('description', '')}")
        return r.get("result", {}).get("value")

    def bild(self, name: str) -> None:
        BILDER.mkdir(parents=True, exist_ok=True)
        r = self.rufen("Page.captureScreenshot", format="png")
        (BILDER / f"{name}.png").write_bytes(base64.b64decode(r["data"]))


def pruefen(kurz: bool) -> list[str]:
    fehler: list[str] = []
    c = Cdp()
    api = "window.pywebview.api"

    def warten_bis(code: str, sekunden: float = 10) -> bool:
        ende = time.time() + sekunden
        while time.time() < ende:
            if c.js(code):
                return True
            time.sleep(0.2)
        return False

    if not warten_bis("!!(window.pywebview && window.pywebview.api && window.App && document.querySelector('#verlauf .paar'))", 30):
        return ["App: Inhalt kam nicht an"]
    time.sleep(1.5)

    # --- Fensterstil und maximiert (die App oeffnet maximiert)
    warten_bis(f"{api}.stand().then(s => s.maximiert)", 8)
    stand = c.js(f"{api}.stand()")
    if not (stand["dicker_rahmen"] and stand["maximieren"] and stand["eingerichtet"]):
        fehler.append(f"Fensterstil: Raender oder Andocken fehlen ({stand})")
    if not stand["maximiert"]:
        fehler.append("Grosse Ansicht öffnet nicht maximiert")
    else:
        breite = c.js("Math.round(innerWidth * devicePixelRatio)")
        hoehe = c.js("Math.round(innerHeight * devicePixelRatio)")
        a = stand["arbeitsflaeche"]
        if abs(breite - (a[2] - a[0])) > 2 or abs(hoehe - (a[3] - a[1])) > 2:
            fehler.append(f"Maximiert nicht genau die Arbeitsfläche: {breite}x{hoehe} statt {a[2]-a[0]}x{a[3]-a[1]}")
    dpr = c.js("devicePixelRatio")
    a = stand["arbeitsflaeche"]
    halb = (int((a[2] - a[0]) / 2 / dpr), int((a[3] - a[1]) / dpr))

    groessen = [("maximiert", None), ("halb", halb), ("klein", (720, 480))]
    schriften = [100] if kurz else [80, 100, 150]
    ansichten = ["gross", "dialog", "menue", "app", "jarvis", "hologramm", "editor", "log"]

    def ansicht(name: str) -> None:
        c.js("App.seite(null); document.getElementById('dialog-grund').hidden = true; document.getElementById('menue').hidden = true")
        if name == "dialog":
            c.js("document.querySelector('.marke.gemerkt').click()")
        elif name == "menue":
            c.js("document.getElementById('buehne').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, clientX: innerWidth - 20, clientY: 80}))")
        elif name != "gross":
            c.js(f"App.seite({json.dumps(name)})")
            if name == "editor":
                c.js("setTimeout(() => document.querySelector('#editor-liste li[data-pfad=\"gedaechtnis/ich.md\"]').click(), 50)")
        time.sleep(0.5)

    for gname, groesse in groessen:
        if groesse is None:
            c.js(f"{api}.stand().then(s => s.maximiert ? 0 : {api}.maximieren_umschalten())")
        else:
            c.js(f"{api}.groesse({groesse[0]}, {groesse[1]})")
        c.js(f"{api}.nach_vorne()")
        time.sleep(1.5)
        if not kurz and c.js(f"{api}.stand()").get("verdeckt"):
            print(f"Hinweis: bei {gname} ist das Fenster von einem anderen verdeckt, das Hologramm zeichnet dann nicht")
        for prozent in schriften:
            c.js(f"App.schrift({prozent})")
            for name in ansichten:
                ansicht(name)
                for f in c.js("App.pruefen()") or []:
                    fehler.append(f"{gname}, {prozent} %, {name}: {f}")
                if not kurz and prozent == 100 and gname in ("maximiert", "klein"):
                    c.bild(f"{gname}_{name}")
    c.js("App.seite(null); App.schrift(100); document.getElementById('dialog-grund').hidden = true")

    # --- Hologramm: in Ruhe gleich viele Bilder wie in Bewegung, auf der Seite zeichnet die grosse Ansicht nicht
    c.js(f"{api}.stand().then(s => s.maximiert ? 0 : {api}.maximieren_umschalten())")
    time.sleep(1)
    c.js("Holo.bildrate(60)")

    def bilder(sekunden: float = 2.0) -> float:
        a0 = c.js("Holo.gezaehlt()")
        time.sleep(sekunden)
        return (c.js("Holo.gezaehlt()") - a0) / sekunden

    c.js("Holo.zustand('wartet')")
    time.sleep(2.5)                     # Uebergang vorbei, wirklich Ruhe
    ruhe = bilder()
    c.js("Holo.zustand('denkt')")
    time.sleep(0.5)
    bewegung = bilder()
    c.js("Holo.zustand('wartet')")
    if ruhe < 50 or abs(ruhe - bewegung) > 8:
        fehler.append(f"Bildrate: in Ruhe {ruhe:.0f}, in Bewegung {bewegung:.0f} Bilder pro Sekunde (soll beide etwa 60)")
    c.js("App.seite('app')")
    time.sleep(0.5)
    seite = bilder(1.5)
    if seite > 1:
        fehler.append(f"Seite Einstellungen offen: die grosse Ansicht zeichnet trotzdem ({seite:.0f} Bilder pro Sekunde)")
    c.js("App.seite('hologramm')")
    time.sleep(0.5)
    vorschau = bilder(1.5)
    if vorschau < 30:
        fehler.append(f"Vorschau auf der Seite Hologramm zeichnet nicht ({vorschau:.0f} Bilder pro Sekunde)")
    c.js("App.seite(null)")
    print(f"Bildrate: Ruhe {ruhe:.0f}, Bewegung {bewegung:.0f}, Seite offen {seite:.0f}, Vorschau {vorschau:.0f}")

    # --- Leiste: Groesse, nicht maximierbar, Pruefung
    c.js(f"{api}.ansicht('leiste')")
    time.sleep(1.2)
    stand = c.js(f"{api}.stand()")
    if stand["maximieren"]:
        fehler.append("Leiste lässt sich maximieren (Doppelklick, Win+Pfeil hoch)")
    for prozent in schriften:
        c.js(f"App.schrift({prozent})")
        time.sleep(0.3)
        for f in c.js("App.pruefen()") or []:
            fehler.append(f"Leiste, {prozent} %: {f}")
    if not kurz:
        c.js("App.schrift(100)")
        c.bild("leiste")
    c.js(f"{api}.groesse(360, 60)")         # kleinste Leiste
    time.sleep(0.8)
    for f in c.js("App.pruefen()") or []:
        fehler.append(f"Leiste klein: {f}")
    if not kurz:
        c.bild("leiste_klein")
    c.js("App.schrift(100)")
    c.js(f"{api}.ansicht('gross')")
    time.sleep(1)

    # --- Schliessen (X) versteckt nur
    c.js("document.querySelector('#kopf .f-zu').click()")
    time.sleep(1.2)
    stand = c.js(f"{api}.stand()")
    if stand["sichtbar"]:
        fehler.append("Schliessen (X) hat das Fenster nicht versteckt")
    c.ws.close()
    return fehler


async def main_async(kurz: bool) -> int:
    from websockets.asyncio.server import serve
    ORDNER.mkdir(parents=True, exist_ok=True)
    jarvis = FalscherJarvis()
    async with serve(jarvis.verbindung, "127.0.0.1", PORT, max_size=None):
        umgebung = dict(os.environ)
        umgebung["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"--remote-debugging-port={CDP}"
        umgebung["JARVIS_STAPEL"] = str(ORDNER / "app_stapel.txt")    # haengt die App, steht hier wo
        (ORDNER / "app_fenster.json").unlink(missing_ok=True)
        app = subprocess.Popen([sys.executable, "-u", "-m", "backend.app", "--port", str(PORT), "--fenster-datei",
                                str(ORDNER / "app_fenster.json"), "--ohne-taste",
                                "--webview-daten", str(ORDNER / "webview")], cwd=WURZEL, env=umgebung)
        try:
            fehler = await asyncio.to_thread(pruefen, kurz)
            if app.poll() is not None:
                fehler.append(f"App ist beendet (Code {app.returncode}), sie sollte nach X nur versteckt sein")
        except Exception as e:
            fehler = [f"Test abgebrochen: {e}"]
        finally:
            app.terminate()
            try:
                app.wait(5)
            except Exception:
                app.kill()
    for f in fehler:
        print("FEHLER", f)
    print(f"Ansichten: {'alles in Ordnung' if not fehler else f'{len(fehler)} Probleme'}")
    if not kurz:
        print(f"Bilder: {BILDER}")
    return 1 if fehler else 0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main_async("--kurz" in sys.argv)))


if __name__ == "__main__":
    main()
