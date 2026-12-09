"""Die App von Jarvis (9a): ein rahmenloses Fenster mit der Oberflaeche aus ui/, gezeigt mit pywebview
(WebView2, die Edge Anzeige von Windows).

Eigener Prozess, gestartet und bewacht von backend/app_dienst.py (pywebview braucht den Hauptfaden,
Jarvis den seinen fuer asyncio). Die Oberflaeche im Fenster verbindet sich selbst mit dem WebSocket von
Jarvis, wie frueher das Browserfenster. Dieser Prozess hier verbindet sich zusaetzlich als "app", nur fuer
Befehle: zeigen, verstecken, umschalten.

Ein Fenster, zwei Ansichten:
  gross   normales Fenster, nicht immer oben
  leiste  kompakte Leiste, immer oben (Einstellung leiste_oben), verschiebbar
Lage und Groesse merkt sich jede Ansicht in data/app_fenster.json.

Win+Shift+J (Einstellung taste_app) zeigt und versteckt die App, eingerichtet mit RegisterHotKey.
Schliessen (Alt+F4) versteckt nur. Beenden geht ueber das Rechtsklick Menue oder das Tray.
Endet Jarvis (auch durch Absturz), endet die App mit.
"""

import argparse
import ctypes
import json
import threading
import time
import webbrowser
from ctypes import wintypes
from pathlib import Path

import webview

from backend import config

WURZEL = Path(__file__).resolve().parent.parent
UI = WURZEL / "ui" / "index.html"

STANDARD_LAGE = {
    "gross": {"x": None, "y": None, "w": 1180, "h": 760},
    "leiste": {"x": None, "y": 40, "w": 620, "h": 116},
}
MIN_GROESSE = {"gross": (720, 480), "leiste": (380, 96)}

fenster: webview.Window | None = None
_lage: dict = {}
_ansicht = "gross"
_sichtbar = False
_schluss = False
_eigene_bewegung_bis = 0.0      # eigene Verschiebungen (Ansicht wechseln) nicht als Olivers Lage merken
_einstellungen: dict = dict(config.EINSTELLUNGEN_STANDARD)
_ws = None                      # Steuerverbindung zu Jarvis
_ws_lock = threading.Lock()


# ---------------------------------------------------------------- Lage merken

def _lage_laden() -> None:
    global _lage, _ansicht
    try:
        gelesen = json.loads(Path(config.APP_FENSTER_DATEI).read_text(encoding="utf-8"))
    except Exception:
        gelesen = {}
    _lage = {k: {**STANDARD_LAGE[k], **(gelesen.get(k) or {})} for k in STANDARD_LAGE}
    _ansicht = gelesen.get("ansicht") if gelesen.get("ansicht") in STANDARD_LAGE else "gross"


_speichern_timer: threading.Timer | None = None


def _lage_speichern_bald() -> None:
    """Schreibt die Lage etwas verzoegert (beim Ziehen kommen viele Meldungen)."""
    global _speichern_timer
    if _speichern_timer is not None:
        _speichern_timer.cancel()
    _speichern_timer = threading.Timer(0.6, _lage_speichern)
    _speichern_timer.daemon = True
    _speichern_timer.start()


def _lage_speichern() -> None:
    datei = Path(config.APP_FENSTER_DATEI)
    try:
        datei.parent.mkdir(parents=True, exist_ok=True)
        tmp = datei.with_suffix(".tmp")
        tmp.write_text(json.dumps({**_lage, "ansicht": _ansicht}, indent=1), encoding="utf-8")
        tmp.replace(datei)
    except Exception as fehler:
        print(f"App: Lage nicht gespeichert ({fehler})")


def _bei_bewegt(x, y) -> None:
    if time.monotonic() < _eigene_bewegung_bis or not _sichtbar:
        return
    _lage[_ansicht].update(x=int(x), y=int(y))
    _lage_speichern_bald()


def _bei_groesse(w, h) -> None:
    if time.monotonic() < _eigene_bewegung_bis or not _sichtbar:
        return
    _lage[_ansicht].update(w=int(w), h=int(h))
    _lage_speichern_bald()


# ---------------------------------------------------------------- Ansicht, zeigen, verstecken

def _bildschirm() -> tuple[int, int]:
    try:
        s = webview.screens[0]
        return s.width, s.height
    except Exception:
        return 1920, 1080


def _ansicht_setzen(name: str) -> None:
    """Groesse, Lage, immer oben und Aussehen fuer eine Ansicht."""
    global _ansicht, _eigene_bewegung_bis
    if name not in STANDARD_LAGE or fenster is None:
        return
    _ansicht = name
    lage = _lage[name]
    bw, bh = _bildschirm()
    w, h = max(MIN_GROESSE[name][0], int(lage["w"])), max(MIN_GROESSE[name][1], int(lage["h"]))
    x = lage["x"] if lage["x"] is not None else (bw - w) // 2
    y = lage["y"] if lage["y"] is not None else (bh - h) // 2
    # Liegt das Fenster ganz ausserhalb (anderer Bildschirm abgesteckt), zurueck in die Mitte
    if not (-w + 80 < x < bw - 80 and 0 <= y < bh - 40):
        x, y = (bw - w) // 2, (bh - h) // 3
    _eigene_bewegung_bis = time.monotonic() + 0.8
    fenster.resize(w, h)
    fenster.move(x, y)
    fenster.on_top = name == "leiste" and bool(_einstellungen.get("leiste_oben", True))
    _js(f"window.App && App.ansichtGesetzt({json.dumps(name)})")
    _lage_speichern_bald()


def zeigen(ansicht: str | None = None) -> None:
    global _sichtbar
    if fenster is None:
        return
    if ansicht in STANDARD_LAGE and ansicht != _ansicht:
        _ansicht_setzen(ansicht)
    fenster.show()
    fenster.restore()
    _sichtbar = True
    _nach_vorne()
    _js("window.App && App.sichtbar(true)")
    _an_jarvis({"typ": "sichtbar", "an": True})


def verstecken() -> None:
    global _sichtbar
    if fenster is None:
        return
    fenster.hide()
    _sichtbar = False
    _js("window.App && App.sichtbar(false)")
    _an_jarvis({"typ": "sichtbar", "an": False})


def umschalten() -> None:
    if _sichtbar:
        verstecken()
    else:
        zeigen()


def _nach_vorne() -> None:
    """Holt das Fenster nach vorne und gibt ihm den Fokus (sonst bleibt es hinter dem aktiven Programm)."""
    try:
        import System
        fenster.native.Invoke(System.Action(lambda: (fenster.native.Activate(), fenster.native.BringToFront())))
    except Exception:
        pass


def _js(code: str) -> None:
    if fenster is None:
        return
    try:
        fenster.evaluate_js(code)
    except Exception:
        pass


# ---------------------------------------------------------------- fuer das JavaScript in der Oberflaeche

class Schnittstelle:
    """Was die Oberflaeche ueber window.pywebview.api aufrufen kann."""

    def ansicht(self, name: str) -> str:
        _ansicht_setzen(name)
        return _ansicht

    def ansicht_wechseln(self) -> str:
        _ansicht_setzen("leiste" if _ansicht == "gross" else "gross")
        return _ansicht

    def verstecken(self) -> None:
        verstecken()

    def info(self) -> dict:
        return {"ansicht": _ansicht, "sichtbar": _sichtbar, "app": True}

    def groesse(self, w: int, h: int) -> None:
        """Groesse aendern ueber den Griff unten rechts (rahmenlos gibt es keinen Rand zum Ziehen)."""
        if fenster is not None:
            mw, mh = MIN_GROESSE[_ansicht]
            fenster.resize(max(mw, int(w)), max(mh, int(h)))

    def oeffnen(self, url: str) -> None:
        """Links aus Antworten im Browser oeffnen, nie im App Fenster."""
        if str(url).startswith(("http://", "https://")):
            webbrowser.open(str(url))


# ---------------------------------------------------------------- Taste fuer ueberall (RegisterHotKey)

_MOD = {"alt": 0x1, "ctrl": 0x2, "strg": 0x2, "shift": 0x4, "win": 0x8}


def _taste_lesen(kombi: str) -> tuple[int, int] | None:
    mods, taste = 0x4000, None          # 0x4000: MOD_NOREPEAT
    for teil in kombi.lower().replace(" ", "").split("+"):
        if teil in _MOD:
            mods |= _MOD[teil]
        elif len(teil) == 1 and teil.isalnum():
            taste = ord(teil.upper())
        elif teil.startswith("f") and teil[1:].isdigit() and 1 <= int(teil[1:]) <= 12:
            taste = 0x6F + int(teil[1:])
        elif teil == "space":
            taste = 0x20
    return (mods, taste) if taste else None


def _taste_faden(kombi: str) -> None:
    user32 = ctypes.windll.user32
    gelesen = _taste_lesen(kombi)
    if gelesen is None:
        print(f"App: Taste {kombi!r} nicht verstanden")
        return
    if not user32.RegisterHotKey(None, 1, gelesen[0], gelesen[1]):
        print(f"App: Taste {kombi} ist schon belegt (anderes Programm), nicht eingerichtet")
        _an_jarvis({"typ": "app_meldung", "text": f"Taste {kombi} ist schon belegt"})
        return
    print(f"App: Taste {kombi} zeigt und versteckt die App")
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312:       # WM_HOTKEY
            try:
                umschalten()
            except Exception as fehler:
                print(f"App: Umschalten fehlgeschlagen ({fehler})")


# ---------------------------------------------------------------- Verbindung zu Jarvis

def _an_jarvis(daten: dict) -> None:
    with _ws_lock:
        ws = _ws
    if ws is None:
        return
    try:
        ws.send(json.dumps(daten))
    except Exception:
        pass


def _verbindung_faden(port: int) -> None:
    """Steuerverbindung: Befehle von Jarvis (Tray, zweiter Start) und die Einstellungen."""
    global _ws, _einstellungen
    from websockets.sync.client import connect
    while not _schluss:
        try:
            with connect(f"ws://127.0.0.1:{port}", open_timeout=5, max_size=None) as ws:
                with _ws_lock:
                    _ws = ws
                ws.send(json.dumps({"typ": "hallo", "rolle": "app"}))
                ws.send(json.dumps({"typ": "sichtbar", "an": _sichtbar}))
                for nachricht in ws:
                    daten = json.loads(nachricht)
                    if daten.get("typ") == "einstellungen":
                        _einstellungen = {**_einstellungen, **(daten.get("werte") or {})}
                        if _ansicht == "leiste" and fenster is not None:
                            fenster.on_top = bool(_einstellungen.get("leiste_oben", True))
                    elif daten.get("typ") == "app":
                        befehl = daten.get("befehl")
                        if befehl == "zeigen":
                            ansicht = daten.get("ansicht")
                            zeigen(None if ansicht in (None, "letzte") else ansicht)
                        elif befehl == "verstecken":
                            verstecken()
                        elif befehl == "umschalten":
                            umschalten()
        except Exception:
            pass
        with _ws_lock:
            _ws = None
        time.sleep(1)


def _eltern_wachen(pid: int) -> None:
    """Endet Jarvis (auch ein Absturz), schliesst sich die App. Sonst gaebe es nach einem Neustart zwei."""
    kernel32 = ctypes.windll.kernel32
    griff = kernel32.OpenProcess(0x00100000, False, pid)     # SYNCHRONIZE
    if not griff:
        return
    kernel32.WaitForSingleObject(griff, 0xFFFFFFFF)
    beenden()


def beenden() -> None:
    global _schluss
    _schluss = True
    if fenster is not None:
        try:
            fenster.destroy()
        except Exception:
            pass


# ---------------------------------------------------------------- Start

def _beim_schliessen():
    """Alt+F4 oder Schliessen: nur verstecken. Beenden geht ueber Menue oder Tray."""
    if _schluss:
        return True
    threading.Thread(target=verstecken, daemon=True).start()
    return False


def _nach_laden() -> None:
    """Ziehen ueber CSS (app-region: drag) einschalten, das kann WebView2 erst nach dem Laden."""
    try:
        import System

        def setzen():
            einst = fenster.native.browser.webview.CoreWebView2.Settings
            einst.IsNonClientRegionSupportEnabled = True
            einst.AreDefaultContextMenusEnabled = False       # eigenes Rechtsklick Menue
            einst.IsZoomControlEnabled = False
        fenster.native.Invoke(System.Action(setzen))
    except Exception as fehler:
        print(f"App: Einstellungen von WebView2 nicht gesetzt ({fehler})")


def _gestartet(port: int, eltern: int | None) -> None:
    fenster.events.closing += _beim_schliessen
    fenster.events.moved += _bei_bewegt
    fenster.events.resized += _bei_groesse
    fenster.events.loaded += _nach_laden
    threading.Thread(target=_verbindung_faden, args=(port,), daemon=True).start()
    threading.Thread(target=_taste_faden, args=(_einstellungen.get("taste_app") or "win+shift+j",),
                     daemon=True).start()
    if eltern:
        threading.Thread(target=_eltern_wachen, args=(eltern,), daemon=True).start()
    _ansicht_setzen(_ansicht)


def main() -> None:
    global fenster, _einstellungen
    teile = argparse.ArgumentParser()
    teile.add_argument("--port", type=int, default=config.WS_PORT)
    teile.add_argument("--eltern", type=int, default=None)
    args = teile.parse_args()
    # Die Taste fuer die App braucht die Einstellung schon vor der Verbindung
    try:
        from backend import einstellungen
        einstellungen.laden()
        _einstellungen = einstellungen.alle()
    except Exception:
        pass
    _lage_laden()
    lage = _lage[_ansicht]
    fenster = webview.create_window(
        "Jarvis", url=f"{UI.as_uri()}?port={args.port}&app=1", js_api=Schnittstelle(),
        width=int(lage["w"]), height=int(lage["h"]), min_size=MIN_GROESSE["leiste"],
        frameless=True, easy_drag=False, hidden=True, background_color="#01040a", text_select=True)
    daten = Path(config.APP_DATEN)
    daten.mkdir(parents=True, exist_ok=True)
    webview.start(_gestartet, (args.port, args.eltern), storage_path=str(daten), private_mode=True)


if __name__ == "__main__":
    main()
