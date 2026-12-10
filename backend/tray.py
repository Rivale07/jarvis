"""Symbol unten rechts neben der Uhr (Tray), mit kleinem Menue.

Menue: Fenster oeffnen, Zuhoeren pausieren oder fortsetzen, Jarvis beenden.
Die Farbe zeigt grob den Zustand, der Text beim Drueberfahren genau.
Laeuft in einem eigenen Faden. Die Aktionen kommen als Aufrufe von main.
"""

import threading
from collections.abc import Callable

_symbol = None
_pausiert = False

# Farbe pro Zustand
_FARBEN = {
    "wartet": "#2f5d9e",
    "hoert": "#2f9e5d",
    "folgefrage": "#2f9e5d",
    "erkennt": "#b08a2f",
    "denkt": "#b08a2f",
    "sucht": "#b08a2f",
    "spricht": "#4f8fdf",
    "unterbrochen": "#2f5d9e",
    "pausiert": "#666666",
    "kein_mikro": "#c0392b",
}


def _bild(farbe: str):
    from PIL import Image, ImageDraw
    bild = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    zeichnen = ImageDraw.Draw(bild)
    zeichnen.ellipse((2, 2, 62, 62), fill=farbe)
    # ein einfaches "J"
    zeichnen.rectangle((34, 14, 42, 42), fill="white")
    zeichnen.pieslice((18, 30, 42, 54), 0, 180, fill="white")
    zeichnen.pieslice((26, 34, 34, 46), 0, 180, fill=farbe)
    return bild


def starten(fenster_oeffnen: Callable[[], None], pausieren: Callable[[bool], None],
            beenden: Callable[[], None]) -> None:
    """Zeigt das Symbol. Kehrt sofort zurueck."""
    global _symbol
    import pystray

    def umschalten(symbol, eintrag):
        pausieren(not _pausiert)

    def schluss(symbol, eintrag):
        symbol.stop()
        beenden()

    menue = pystray.Menu(
        # 9a: Klick aufs Symbol zeigt oder versteckt die App (Standard Eintrag)
        pystray.MenuItem("App zeigen / verstecken", lambda s, e: fenster_oeffnen(), default=True),
        pystray.MenuItem(lambda e: "Mikro wieder an" if _pausiert else "Mikro stumm", umschalten),
        pystray.MenuItem("Ablaufprotokoll live", lambda s, e: _protokoll_live()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Jarvis beenden", schluss),
    )
    _symbol = pystray.Icon("jarvis", _bild(_FARBEN["wartet"]), "Jarvis: Startet ...", menue)

    def bereit(symbol):
        symbol.visible = True
        print("Tray Symbol ist da")

    def laufen():
        # Fehler hier landen sonst nirgends (Test 2026-11-30: kein Symbol, nichts im Log)
        try:
            _symbol.run(setup=bereit)
        except Exception as fehler:
            import traceback
            print(f"Tray Symbol Fehler: {fehler}")
            traceback.print_exc()

    threading.Thread(target=laufen, daemon=True).start()


def _protokoll_live() -> None:
    """Oeffnet das Ablaufprotokoll von heute in einem Fenster, das mitlaeuft."""
    try:
        from backend import protokoll
        protokoll.live_oeffnen()
    except Exception as fehler:
        print(f"Tray: Protokoll nicht geoeffnet ({fehler})")


def zustand(name: str, text: str) -> None:
    """Farbe und Text an den Zustand von Jarvis anpassen."""
    global _pausiert
    if _symbol is None:
        return
    if name == "pausiert":
        _pausiert = True
    elif name == "wartet":
        _pausiert = False
    try:
        _symbol.icon = _bild(_FARBEN.get(name, _FARBEN["wartet"]))
        titel = f"Jarvis: {text}" + (f"\nMikro: {_mikro}" if _mikro else "")
        _symbol.title = titel[:127]      # Windows erlaubt hoechstens 127 Zeichen
        _symbol.update_menu()
    except Exception as fehler:
        print(f"Tray Symbol: Zustand nicht gesetzt ({fehler})")


_mikro = ""


def mikro(name: str) -> None:
    """Merkt sich, welches Mikro gerade laeuft, fuer den Text beim Drueberfahren."""
    global _mikro
    _mikro = name


def beenden() -> None:
    if _symbol is not None:
        try:
            _symbol.stop()
        except Exception:
            pass
