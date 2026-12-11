"""Die App von Jarvis (9a): ein rahmenloses Fenster mit der Oberflaeche aus ui/, gezeigt mit pywebview
(WebView2, die Edge Anzeige von Windows).

Eigener Prozess, gestartet und bewacht von backend/app_dienst.py (pywebview braucht den Hauptfaden,
Jarvis den seinen fuer asyncio). Die Oberflaeche im Fenster verbindet sich selbst mit dem WebSocket von
Jarvis, wie frueher das Browserfenster. Dieser Prozess hier verbindet sich zusaetzlich als "app", nur fuer
Befehle: zeigen, verstecken, umschalten.

Ein Fenster, zwei Ansichten:
  gross   echtes Fenster (9b): oeffnet maximiert (die Taskleiste bleibt sichtbar), Raender zum Ziehen, Andocken
          (an den oberen Rand ziehen, Win+Pfeile), Doppelklick auf den Kopf maximiert und stellt wieder her.
          Oben rechts Minimieren, Maximieren und Schliessen wie bei Windows (backend/fensterrahmen.py)
  leiste  kompakte, niedrige Leiste, immer oben (Einstellung leiste_oben), verschiebbar, Raender zum Ziehen
Lage, Groesse und ob maximiert merkt sich jede Ansicht in data/app_fenster.json.

Win+Shift+J (Einstellung taste_app) zeigt und versteckt die App, eingerichtet mit RegisterHotKey.
Schliessen (der Knopf, Alt+F4) versteckt nur ins Tray, Jarvis hoert weiter. Beenden geht ueber das Rechtsklick
Menue oder das Tray. Endet Jarvis (auch durch Absturz), endet die App mit.

Das Hologramm zeichnet nur, wenn man es sieht: nicht versteckt, nicht minimiert, nicht ganz verdeckt.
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

from backend import config, fensterrahmen

WURZEL = Path(__file__).resolve().parent.parent
UI = WURZEL / "ui" / "index.html"

STANDARD_LAGE = {
    "gross": {"x": None, "y": None, "w": 1180, "h": 760, "max": True},
    "leiste": {"x": None, "y": 40, "w": 560, "h": 76},
}
MIN_GROESSE = {"gross": (720, 480), "leiste": (360, 60)}
MAX_GROESSE = {"gross": (0, 0), "leiste": (0, 150)}          # 0 = keine Grenze

fenster: webview.Window | None = None
_lage: dict = {}
_ansicht = "gross"
_sichtbar = False
_schluss = False
_eigene_bewegung_bis = 0.0      # eigene Verschiebungen (Ansicht wechseln) nicht als Olivers Lage merken
_einstellungen: dict = dict(config.EINSTELLUNGEN_STANDARD)
_ws = None                      # Steuerverbindung zu Jarvis
_ws_lock = threading.Lock()
_hwnd = 0                       # Fenster Handle (fuer fensterrahmen)
_minimiert = False
_verdeckt = False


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
    _fensterstand_pruefen()
    if time.monotonic() < _eigene_bewegung_bis or not _sichtbar or _minimiert:
        return
    if _hwnd and fensterrahmen.maximiert(_hwnd):
        return                      # maximiert: die Groesse fuers Wiederherstellen bleibt die alte
    _lage[_ansicht].update(w=int(w), h=int(h))
    _lage_speichern_bald()


_war_maximiert = None


def _fensterstand_pruefen() -> None:
    """Nach jeder Groessenaenderung: maximiert oder minimiert? Merken und der Oberflaeche sagen."""
    global _war_maximiert, _minimiert
    if not _hwnd:
        return
    mini = bool(ctypes.windll.user32.IsIconic(_hwnd))
    maxi = fensterrahmen.maximiert(_hwnd)
    if mini != _minimiert:
        _minimiert = mini
        _js(f"window.App && App.sichtbar({json.dumps(_sichtbar and not mini and not _verdeckt)})")
    if mini:
        return
    if maxi != _war_maximiert:
        _war_maximiert = maxi
        if _ansicht == "gross" and _sichtbar and time.monotonic() >= _eigene_bewegung_bis:
            _lage["gross"]["max"] = maxi
            _lage_speichern_bald()
        _js(f"window.App && App.maximiert({json.dumps(maxi)})")
        try:
            import System
            fenster.native.BeginInvoke(System.Action(lambda: fensterrahmen.rand_setzen(fenster.native, True)))
        except Exception:
            pass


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
    if _hwnd:
        _im_faden(lambda: _grenzen_fuer(name))
        if fensterrahmen.maximiert(_hwnd) or ctypes.windll.user32.IsIconic(_hwnd):
            _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 9))      # SW_RESTORE, dann die Groesse
    fenster.resize(w, h)
    fenster.move(x, y)
    _oben_setzen(name == "leiste" and bool(_einstellungen.get("leiste_oben", True)))
    if name == "gross" and lage.get("max") and _sichtbar and _hwnd:
        _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 3))          # SW_MAXIMIZE
    _js(f"window.App && App.ansichtGesetzt({json.dumps(name)})")
    _lage_speichern_bald()


def _grenzen_fuer(name: str) -> None:
    """Kleinste und groesste Groesse und ob maximieren geht, je nach Ansicht (im Faden des Fensters)."""
    fensterrahmen.grenzen_setzen(_hwnd, *MIN_GROESSE[name], *MAX_GROESSE[name])
    fensterrahmen.maximieren_erlaubt(_hwnd, name == "gross")
    try:
        import System.Drawing
        f = (ctypes.windll.user32.GetDpiForWindow(_hwnd) or 96) / 96
        fenster.native.MinimumSize = System.Drawing.Size(round(MIN_GROESSE[name][0] * f), round(MIN_GROESSE[name][1] * f))
    except Exception:
        pass


_oben = False


def _oben_setzen(an: bool) -> None:
    """Immer oben ein oder aus. Nie fenster.on_top aus einem anderen Faden: das setzt TopMost direkt, haelt dabei
    Python fest und wartet auf das Fenster, das seinerseits auf Python wartet (App hing beim Start, 9b)."""
    global _oben
    _oben = an
    if fenster.native is None:
        fenster.on_top = an             # noch kein Fenster: pywebview merkt es sich nur
    else:
        _im_faden(lambda: setattr(fenster.native, "TopMost", an))


def _im_faden(aufruf) -> None:
    """Etwas im Faden des Fensters ausfuehren (WinForms will das so) und warten, bis es fertig ist."""
    try:
        import System
        fenster.native.Invoke(System.Action(aufruf))
    except Exception as fehler:
        print(f"App: im Fenster Faden fehlgeschlagen ({fehler})")


def zeigen(ansicht: str | None = None) -> None:
    global _sichtbar, _eigene_bewegung_bis
    if fenster is None:
        return
    if ansicht in STANDARD_LAGE and ansicht != _ansicht:
        _ansicht_setzen(ansicht)
    _eigene_bewegung_bis = time.monotonic() + 0.8
    fenster.show()
    if _hwnd:
        # Wiederherstellen, wie es war: grosse Ansicht maximiert, wenn sie es beim Verstecken war
        maxi = _ansicht == "gross" and _lage["gross"].get("max")
        _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 3 if maxi else 9))
    else:
        fenster.restore()
    _sichtbar = True
    _nach_vorne()
    _js(f"window.App && App.sichtbar({json.dumps(not _verdeckt)})")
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
    """JavaScript in der Oberflaeche ausfuehren, ohne zu warten. evaluate_js wartet auf den Faden des Fensters:
    aus einem Fensterereignis aufgerufen (Groesse geaendert) hing sonst alles (9b)."""
    if fenster is None:
        return

    def ausfuehren():
        try:
            fenster.evaluate_js(code)
        except Exception:
            pass
    threading.Thread(target=ausfuehren, daemon=True).start()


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
        return {"ansicht": _ansicht, "sichtbar": _sichtbar, "app": True,
                "maximiert": bool(_hwnd and fensterrahmen.maximiert(_hwnd))}

    def minimieren(self) -> None:
        if _hwnd:
            _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 6))      # SW_MINIMIZE

    def maximieren_umschalten(self) -> None:
        if _hwnd and _ansicht == "gross":
            maxi = fensterrahmen.maximiert(_hwnd)
            _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 9 if maxi else 3))

    def groesse(self, w: int, h: int) -> None:
        """Groesse setzen (fuer den Test der Ansichten). Maximiert wird vorher wiederhergestellt."""
        if fenster is not None:
            if _hwnd and fensterrahmen.maximiert(_hwnd):
                _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 9))
            mw, mh = MIN_GROESSE[_ansicht]
            fenster.resize(max(mw, int(w)), max(mh, int(h)))

    def stand(self) -> dict:
        """Fuer den Test: Fensterstil, Lage, maximiert, Arbeitsflaeche."""
        r = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(_hwnd, ctypes.byref(r))
        return {**fensterrahmen.stilpruefung(_hwnd), "maximiert": fensterrahmen.maximiert(_hwnd),
                "minimiert": bool(ctypes.windll.user32.IsIconic(_hwnd)), "sichtbar": _sichtbar,
                "rechteck": [r.left, r.top, r.right, r.bottom],
                "arbeitsflaeche": list(fensterrahmen.arbeitsflaeche(_hwnd)), "ansicht": _ansicht,
                "verdeckt": _verdeckt}

    def nach_vorne(self) -> None:
        """Fuer den Test der Ansichten: Fenster nach vorne (sonst ist es verdeckt und zeichnet nicht)."""
        _nach_vorne()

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
                            _oben_setzen(bool(_einstellungen.get("leiste_oben", True)))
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


def _rahmen_einrichten() -> None:
    """9b: Raender, Andocken und Maximieren wie bei einem normalen Fenster (backend/fensterrahmen.py)."""
    global _hwnd
    if _hwnd or fenster.native is None:
        return                      # schon eingerichtet (die Seite kann mehrmals laden)

    def einrichten():
        global _hwnd
        _hwnd = fensterrahmen.einrichten(fenster.native)
        _grenzen_fuer(_ansicht)
    _im_faden(einrichten)
    # Kam "zeigen" schon vorher, jetzt maximieren, wie es sich die Ansicht gemerkt hat
    if _hwnd and _sichtbar and _ansicht == "gross" and _lage["gross"].get("max"):
        _im_faden(lambda: ctypes.windll.user32.ShowWindow(_hwnd, 3))


def _verdeckt_faden() -> None:
    """Ist das Fenster ganz von einem anderen verdeckt (z. B. ein Programm im Vollbild davor), zeichnet das
    Hologramm nicht. Schaut jede Sekunde, ob das Fenster ganz vorne sein Rechteck ganz zudeckt."""
    global _verdeckt
    user32 = ctypes.windll.user32
    while not _schluss:
        time.sleep(1)
        if not _hwnd or not _sichtbar:
            continue
        vorne = user32.GetForegroundWindow()
        neu = False
        if vorne and vorne != _hwnd and not _oben and user32.IsWindowVisible(vorne) and not user32.IsIconic(vorne):
            a, b = wintypes.RECT(), wintypes.RECT()
            user32.GetWindowRect(_hwnd, ctypes.byref(a))
            user32.GetWindowRect(vorne, ctypes.byref(b))
            neu = b.left <= a.left and b.top <= a.top and b.right >= a.right and b.bottom >= a.bottom
        if neu != _verdeckt:
            _verdeckt = neu
            _js(f"window.App && App.sichtbar({json.dumps(_sichtbar and not _minimiert and not neu)})")


def _gestartet(port: int, eltern: int | None, taste: bool) -> None:
    fenster.events.closing += _beim_schliessen
    fenster.events.moved += _bei_bewegt
    fenster.events.resized += _bei_groesse
    fenster.events.loaded += _nach_laden
    # Rahmen erst, wenn die Seite geladen ist: vorher haelt er WebView2 beim Starten auf (die Seite blieb leer)
    fenster.events.loaded += lambda: threading.Thread(target=_rahmen_einrichten, daemon=True).start()
    threading.Thread(target=_verbindung_faden, args=(port,), daemon=True).start()
    if taste:
        threading.Thread(target=_taste_faden, args=(_einstellungen.get("taste_app") or "win+shift+j",),
                         daemon=True).start()
    if eltern:
        threading.Thread(target=_eltern_wachen, args=(eltern,), daemon=True).start()
    threading.Thread(target=_verdeckt_faden, daemon=True).start()
    _ansicht_setzen(_ansicht)


def main() -> None:
    global fenster, _einstellungen
    teile = argparse.ArgumentParser()
    teile.add_argument("--port", type=int, default=config.WS_PORT)
    teile.add_argument("--eltern", type=int, default=None)
    # fuer den Test der Ansichten: eigene Datei fuer die Lage, keine Taste fuer ueberall
    teile.add_argument("--fenster-datei", default=None)
    teile.add_argument("--ohne-taste", action="store_true")
    teile.add_argument("--webview-daten", default=None)     # eigener Ordner, sonst teilt WebView2 den Prozess
    args = teile.parse_args()
    import os
    if os.environ.get("JARVIS_STAPEL"):        # nur im Test der Ansichten: wo haengt es?
        import faulthandler
        faulthandler.dump_traceback_later(20, repeat=True, file=open(os.environ["JARVIS_STAPEL"], "w"))
    if args.fenster_datei:
        config.APP_FENSTER_DATEI = Path(args.fenster_datei)
    if args.webview_daten:
        config.APP_DATEN = Path(args.webview_daten)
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
        "Jarvis", url=f"{UI.as_uri()}#port={args.port}&app=1", js_api=Schnittstelle(),
        width=int(lage["w"]), height=int(lage["h"]), min_size=MIN_GROESSE["leiste"],
        frameless=True, easy_drag=False, hidden=True, background_color="#01040a", text_select=True)
    daten = Path(config.APP_DATEN)
    daten.mkdir(parents=True, exist_ok=True)
    webview.start(_gestartet, (args.port, args.eltern, not args.ohne_taste), storage_path=str(daten), private_mode=True)


if __name__ == "__main__":
    main()
