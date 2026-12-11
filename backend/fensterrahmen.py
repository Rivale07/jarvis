"""Echtes Windows Fensterverhalten fuer das rahmenlose App Fenster (9b).

pywebview macht ein rahmenloses Fenster ohne Rand: es laesst sich nicht an den Raendern ziehen, kennt kein
Andocken (Snap, Win+Pfeile) und deckt maximiert die Taskleiste zu. Hier bekommt das Fenster die Eigenschaften
eines normalen Fensters zurueck, ohne den sichtbaren Rahmen:
  - Fensterstil mit dickem Rahmen und Maximieren Knopf (das braucht Windows fuer Snap und Win+Pfeile)
  - WM_NCCALCSIZE: die ganze Flaeche gehoert der Oberflaeche, ein Rahmen wird nicht gezeichnet;
    maximiert genau die Arbeitsflaeche (die Taskleiste bleibt sichtbar)
  - ein schmaler Rand (RAND px) rund um die Oberflaeche gehoert dem Fenster selbst, dort meldet WM_NCHITTEST
    die Raender und Ecken, Windows zieht dann selbst (Mauszeiger, Snap Vorschau, alles wie gewohnt)
  - WM_GETMINMAXINFO: kleinste und groesste Groesse je Ansicht (die Leiste bleibt niedrig)
  - Ziehen an der Kopfleiste und Doppelklick dort macht WebView2 selbst (CSS app-region: drag)

Die Fensterprozedur ist ein kleines C# Stueck (NativeWindow), das .NET beim Start selbst uebersetzt (der
Uebersetzer gehoert zu Windows). Eine Fensterprozedur in Python haengte: jede Nachricht brauchte Python, und
wartete ein anderer Python Faden gerade auf das Fenster, wartete das Fenster auf ihn (9b, ausprobiert).
Einrichten muss man im Faden des Fensters und erst, wenn die Seite geladen ist (sonst bleibt sie leer).
"""

import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

GWL_STYLE = -16
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_SYSMENU = 0x00080000
SWP_FRAMECHANGED, SWP_NOZORDER, SWP_NOACTIVATE = 0x0020, 0x4, 0x10
MONITOR_DEFAULTTONEAREST = 2
RAND = 6            # Breite des Randes zum Ziehen, in logischen Pixeln (wird mit der Skalierung multipliziert)

user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.GetDpiForWindow.restype = wintypes.UINT

CSHARP = r"""
using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class JarvisRahmen : NativeWindow {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int l, t, r, b; }
    [StructLayout(LayoutKind.Sequential)] public struct MONITORINFO { public int cb; public RECT mon; public RECT work; public int flags; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int x, y; }
    [StructLayout(LayoutKind.Sequential)] public struct MINMAXINFO { public POINT res, maxSize, maxPos, minTrack, maxTrack; }
    [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, int f);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO i);
    [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr DefWindowProc(IntPtr h, int msg, IntPtr w, IntPtr l);

    public int Rand = 6;
    public bool RandAn = true;
    public int MinB, MinH, MaxB, MaxH;

    public JarvisRahmen(IntPtr h) { AssignHandle(h); }

    float F() { uint d = GetDpiForWindow(Handle); return (d == 0 ? 96 : d) / 96f; }

    protected override void WndProc(ref Message m) {
        if (m.Msg == 0x83 && m.WParam != IntPtr.Zero) {             // WM_NCCALCSIZE: kein Rahmen
            if (IsZoomed(Handle)) {                                  // maximiert: genau die Arbeitsflaeche
                MONITORINFO mi = new MONITORINFO();
                mi.cb = Marshal.SizeOf(mi);
                GetMonitorInfo(MonitorFromWindow(Handle, 2), ref mi);
                Marshal.StructureToPtr(mi.work, m.LParam, false);
            }
            m.Result = IntPtr.Zero;
            return;
        }
        if (m.Msg == 0x86) {                                         // WM_NCACTIVATE: Rahmen nicht neu zeichnen
            m.Result = DefWindowProc(Handle, m.Msg, m.WParam, new IntPtr(-1));
            return;
        }
        if (m.Msg == 0x84 && RandAn && !IsZoomed(Handle)) {         // WM_NCHITTEST: Raender und Ecken
            long lp = m.LParam.ToInt64();
            int x = (short)(lp & 0xFFFF), y = (short)((lp >> 16) & 0xFFFF);
            RECT r; GetWindowRect(Handle, out r);
            int b = (int)Math.Round(Rand * F()), e = b * 3;
            bool li = x < r.l + b, re = x >= r.r - b, ob = y < r.t + b, un = y >= r.b - b;
            bool liE = x < r.l + e, reE = x >= r.r - e, obE = y < r.t + e, unE = y >= r.b - e;
            int hit = 0;
            if ((ob && liE) || (li && obE)) hit = 13;
            else if ((ob && reE) || (re && obE)) hit = 14;
            else if ((un && liE) || (li && unE)) hit = 16;
            else if ((un && reE) || (re && unE)) hit = 17;
            else if (li) hit = 10; else if (re) hit = 11; else if (ob) hit = 12; else if (un) hit = 15;
            if (hit != 0) { m.Result = new IntPtr(hit); return; }
        }
        if (m.Msg == 0x24) {                                         // WM_GETMINMAXINFO: Grenzen je Ansicht
            base.WndProc(ref m);
            MINMAXINFO mm = (MINMAXINFO)Marshal.PtrToStructure(m.LParam, typeof(MINMAXINFO));
            float f = F();
            if (MinB > 0) { mm.minTrack.x = (int)(MinB * f); mm.minTrack.y = (int)(MinH * f); }
            if (MaxB > 0) mm.maxTrack.x = (int)(MaxB * f);
            if (MaxH > 0) mm.maxTrack.y = (int)(MaxH * f);
            Marshal.StructureToPtr(mm, m.LParam, false);
            return;
        }
        base.WndProc(ref m);
    }
}
"""

_klasse = None
_rahmen: dict[int, object] = {}       # hwnd -> JarvisRahmen (sonst raeumt .NET ihn weg)


def _uebersetzen():
    """Das C# Stueck einmal uebersetzen (im Speicher, nichts wird gespeichert oder installiert)."""
    global _klasse
    if _klasse is not None:
        return _klasse
    import clr  # noqa: F401
    from Microsoft.CSharp import CSharpCodeProvider
    from System.CodeDom.Compiler import CompilerParameters
    teile = CompilerParameters()
    teile.GenerateInMemory = True
    for ref in ("System.dll", "System.Windows.Forms.dll", "System.Drawing.dll"):
        teile.ReferencedAssemblies.Add(ref)
    ergebnis = CSharpCodeProvider().CompileAssemblyFromSource(teile, CSHARP)
    if ergebnis.Errors.HasErrors:
        raise RuntimeError("; ".join(str(f) for f in ergebnis.Errors))
    _klasse = ergebnis.CompiledAssembly.GetType("JarvisRahmen")
    return _klasse


class _Margins(ctypes.Structure):
    _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("o", ctypes.c_int), ("u", ctypes.c_int)]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def maximiert(hwnd: int) -> bool:
    return bool(user32.IsZoomed(hwnd))


def arbeitsflaeche(hwnd: int) -> tuple[int, int, int, int]:
    """Arbeitsflaeche des Bildschirms, auf dem das Fenster liegt (ohne Taskleiste): links, oben, rechts, unten."""
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(info)
    user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST), ctypes.byref(info))
    r = info.rcWork
    return r.left, r.top, r.right, r.bottom


def _rand_px(hwnd: int) -> int:
    return round(RAND * (user32.GetDpiForWindow(hwnd) or 96) / 96)


def einrichten(form) -> int:
    """Im Faden des Fensters aufrufen, mit dem WinForms Fenster von pywebview (fenster.native)."""
    import System
    hwnd = int(form.Handle.ToInt64())
    if hwnd in _rahmen:
        return hwnd
    vorher = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(vorher))      # der neue Stil soll die Groesse nicht aendern
    rahmen = System.Activator.CreateInstance(_uebersetzen(), form.Handle)
    rahmen.Rand = RAND
    _rahmen[hwnd] = rahmen
    stil = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    stil |= WS_THICKFRAME | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_SYSMENU | WS_CAPTION
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, stil)
    # 1 px Rand fuer DWM: Windows zeichnet dann den Schatten und die runden Ecken von Windows 11
    dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(_Margins(0, 0, 1, 0)))
    user32.SetWindowPos(hwnd, None, vorher.left, vorher.top, vorher.right - vorher.left, vorher.bottom - vorher.top,
                        SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE)
    rand_setzen(form, True)
    return hwnd


def rand_setzen(form, an: bool) -> None:
    """Den Rand zum Ziehen frei lassen (die Oberflaeche rueckt um RAND nach innen). Maximiert gibt es keinen."""
    import System.Windows.Forms as WinForms
    hwnd = int(form.Handle.ToInt64())
    if hwnd in _rahmen:
        _rahmen[hwnd].RandAn = an
    b = _rand_px(hwnd) if an and not maximiert(hwnd) else 0
    form.Padding = WinForms.Padding(b)


def grenzen_setzen(hwnd: int, min_b: int, min_h: int, max_b: int = 0, max_h: int = 0) -> None:
    """Kleinste und groesste Groesse beim Ziehen an den Raendern (Leiste: niedrige Hoehe), logische Pixel."""
    r = _rahmen.get(hwnd)
    if r is not None:
        r.MinB, r.MinH, r.MaxB, r.MaxH = min_b, min_h, max_b, max_h


def maximieren_erlaubt(hwnd: int, ja: bool) -> None:
    """Die Leiste soll sich nicht maximieren (Doppelklick, Win+Pfeil hoch), die grosse Ansicht schon."""
    stil = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    stil = stil | WS_MAXIMIZEBOX if ja else stil & ~WS_MAXIMIZEBOX
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, stil)


def stilpruefung(hwnd: int) -> dict:
    """Fuer den Test: hat das Fenster alles, was Windows fuer Snap und Win+Pfeile braucht?"""
    stil = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    return {"dicker_rahmen": bool(stil & WS_THICKFRAME), "maximieren": bool(stil & WS_MAXIMIZEBOX),
            "minimieren": bool(stil & WS_MINIMIZEBOX), "eingerichtet": hwnd in _rahmen}
