"""Testgehirn (9b): ein falsches Claude mit festen Antworten, fuer Stufe A des Ablauftests.

Braucht kein Abo und keine Verbindung. Eingeschaltet mit config.BRAIN_BACKEND = "test" (macht der Ablauftest
selbst, Jarvis im Alltag nie). Es benimmt sich nach aussen wie backend/brain/claude_code.py: fragen() liefert
die Antwort Stueck fuer Stueck, mit einer kurzen Denkzeit vorher, meldet Werkzeuge ueber bei_werkzeug() und
schreibt die Zeichen [ABGABE], [RUHE], [MERKEN] und [MERKEN ANTWORT] wie das echte Claude. Fehler wie das volle
Limit oder eine abgelaufene Anmeldung kommen mit genau den Texten, die Claude Code dann meldet.

Dazu spielt es den Gedaechtnis-Schreiber (schreiben()): einfache, feste Aenderungen an den Dateien, mit einer
kurzen Wartezeit, damit Sperre, "Gemerkt" und Rueckgaengig echt geprueft werden.

Was es antwortet, steht in REGELN (Muster auf die Frage des Nutzers). Ein Test kann die naechste Antwort auch
fest vorgeben: drehbuch([...]). Was gefragt wurde, steht in AUFRUFE.
"""

import re
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from backend import config

# Denkzeit bis zum ersten Stueck, wie das echte, aufgewaermte Claude (Ablauftest 2026-12-10: erster Ton bei
# Sonnet 1,1 s nach der Frage, mit Stimme). Anders lange, faellt z. B. ein "Sei still" in einen anderen Moment
# der Antwort als mit dem echten Claude und der Fall prueft etwas anderes.
DENKZEIT = {"haiku": 1.0, "sonnet": 0.6, "opus": 1.0}   # Haiku: "Schiess los." kam echt nach 1,0 s (Fall fortsetzung)
STUECK_S = 0.015            # Abstand der Stuecke beim Schreiben
SCHREIBER_S = 1.5           # so lange "arbeitet" der Schreiber

# Texte, wie Claude Code sie meldet (aus dem Protokoll vom 2026-12-06 und 2026-12-07, Anmeldung nach Claude Code)
FEHLER = {
    "limit": "Claude meldet einen Fehler: You've hit your 5-hour limit · resets 5pm (Europe/Paris)",
    "limit_woche": "Claude meldet einen Fehler: You've hit your weekly limit · resets 12am (Europe/Paris)",
    "anmeldung": ('Claude meldet einen Fehler: Failed to authenticate. API Error: 401 {"type":"error","error":'
                  '{"type":"authentication_error","message":"OAuth token has expired. Please obtain a new token '
                  'or refresh your existing token."}} · Please run /login'),
}

ROM = ("Rom wurde der Legende nach 753 vor Christus von Romulus gegründet. Zuerst regierten Könige, bis die Römer "
       "um 509 vor Christus den letzten vertrieben. Danach entstand die Republik mit Konsuln und einem Senat. "
       "In den folgenden Jahrhunderten eroberte Rom erst Italien und dann den ganzen Mittelmeerraum. "
       "Die Punischen Kriege gegen Karthago waren dabei besonders wichtig. Bürgerkriege schwächten die Republik "
       "im ersten Jahrhundert vor Christus stark. Im Jahr 27 vor Christus wurde Augustus der erste Kaiser. "
       "Danach folgte eine lange Zeit des Friedens, die Pax Romana. Später wurde das Reich in Ost und West "
       "geteilt. Im Jahr 476 endete das Weströmische Reich, Ostrom bestand noch bis 1453.")
TCP = ("TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen "
       "kommen. Es sitzt auf dem unzuverlässigen IP und macht daraus eine saubere Verbindung. Zuerst baut TCP die "
       "Verbindung mit einem Drei-Wege-Handschlag auf, mit den Paketen SYN, SYN-ACK und ACK. Danach bekommt jedes "
       "Byte eine Sequenznummer, damit der Empfänger die Reihenfolge wiederherstellen kann. Der Empfänger "
       "bestätigt, was angekommen ist. Fehlt eine Bestätigung, schickt der Sender das Stück noch einmal. "
       "Mit dem Fenster steuert TCP, wie viel auf einmal unterwegs sein darf. Am Ende bauen beide Seiten die "
       "Verbindung mit FIN und ACK wieder ab.")
TCP_WEITER = ("Nach dem Aufbau bekommt jedes Byte eine Sequenznummer, damit der Empfänger die Reihenfolge "
              "wiederherstellen kann. Der Empfänger bestätigt, was angekommen ist, und fehlt eine Bestätigung, "
              "schickt der Sender das Stück noch einmal. Am Ende bauen beide Seiten die Verbindung wieder ab.")


def _t(text: str) -> list:
    return [("text", text)]


# (Muster auf die Frage, nur mit Vorspann [Schnelles Gehirn] / nur fuer Modell, Antwort)
# Die Antwort ist eine Liste von Schritten: ("text", "..."), ("werkzeug", name, eingaben, sekunden),
# ("warten", sekunden), ("fehler", art aus FEHLER)
REGELN: list[tuple[str, dict, list]] = [
    (r"^sag (bitte )?genau diesen satz und sonst nichts:\s*(?P<satz>.+)$", {}, [("satz",)]),
    (r"denk gründlich|warum der himmel blau", {"vorspann": True}, _t("[ABGABE]")),
    (r"^\[übergabe", {}, []),                      # Antwort von Sonnet nach der Abgabe, siehe _antwort
    (r"lass gut sein|passt schon", {}, _t("[RUHE]")),
    (r"geschichte von rom", {}, _t(ROM)),
    (r"erklär mir ausführlich, wie tcp", {}, _t(TCP)),
    (r"wo warst du", {}, _t("Ganz am Anfang. Ich hatte nur gesagt, dass TCP Daten zuverlässig und in der "
                            "richtigen Reihenfolge überträgt.")),
    (r"mach (bitte )?weiter", {}, _t(TCP_WEITER)),
    (r"frankreich", {}, _t("Paris.")),
    (r"deutschland", {}, _t("Berlin.")),
    (r"italien", {}, _t("Rom.")),
    (r"spanien\.?$", {}, _t("Schiess los.")),      # "Ich hab da eine Frage zu Spanien." (erster Teil)
    (r"spanien|dort eigentlich die hauptstadt", {}, _t("Madrid.")),
    (r"zwei plus zwei|2 plus 2", {}, _t("Vier.")),
    (r"wie spät|zeit\??$", {}, _t("Kurz nach zehn.")),
    (r"news", {}, _t("Heute gibt es nichts Besonderes.")),
    (r"jacke|wetter", {}, [("werkzeug", "mcp__jarvis__wetter", {"ort": "St. Gallen"}, 0.4),
                           ("text", "Ja, morgen wird es kalt und nass. Nimm eine Jacke mit.")]),
    (r"such im netz|im netz nach", {}, [("text", "Ich schau nach. "),
                                        ("werkzeug", "WebSearch", {"query": "Testsuche Jarvis"}, 0.4),
                                        ("werkzeug", "WebFetch", {"url": "https://www.srf.ch/news/test-seite"}, 0.3),
                                        ("werkzeug", "WebFetch", {"url": "https://de.wikipedia.org/wiki/Jarvis"}, 0.3),
                                        ("text", "Gefunden hab ich zwei Seiten dazu.")]),
    (r"streich den termin", {}, _t("Welchen Termin meinst du, den Zahnarzt oder den Coiffeur?")),
    (r"merk dir das\.?$", {}, _t("Mach ich. [MERKEN ANTWORT]")),
    (r"merk dir|notier dir|speicher dir", {}, _t("Mach ich. [MERKEN]")),
    (r"^\[meldung vom gedächtnis-schreiber", {}, _t("Kurze Rückfrage vom Speichern: Welchen Termin meinst du?")),
    (r"^kurzer systemtest", {}, _t("OK")),
]

AUFRUFE: list[dict] = []            # jede Frage: {"modell", "frage", "zeit"}
SCHREIBER_AUFRUFE: list[str] = []
_drehbuch: list[list] = []
_lock = threading.Lock()
_bei_werkzeug = None
ECHTE_AUFRUFE = 0                   # Aufrufe an das echte Claude: beim Testgehirn immer 0


def drehbuch(*antworten: list) -> None:
    """Die naechsten Antworten fest vorgeben (Liste von Schritten, wie in REGELN), vor den Regeln."""
    with _lock:
        _drehbuch.extend(antworten)


def zuruecksetzen() -> None:
    with _lock:
        _drehbuch.clear()
    AUFRUFE.clear()
    SCHREIBER_AUFRUFE.clear()


def bei_werkzeug(aufruf) -> None:
    global _bei_werkzeug
    _bei_werkzeug = aufruf


def vorbereiten(modell: str) -> None:
    """Nichts aufzuwaermen."""


def neu_starten() -> None:
    """Ein neues Gespraech: fuer das Testgehirn gibt es nichts zu vergessen."""


def _frage(text: str) -> tuple[str, bool]:
    """Die eigentliche Frage des Nutzers ist die letzte Zeile (davor stehen Zeit, Hinweise, Gedaechtnis)."""
    vorspann = config.ABGABE_VORSPANN in text
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    return (zeilen[-1] if zeilen else ""), vorspann


def _antwort(frage: str, vorspann: bool, modell: str) -> list:
    with _lock:
        if _drehbuch:
            return _drehbuch.pop(0)
    klein = frage.lower()
    if klein.startswith("[übergabe"):
        # Sonnet beantwortet die abgegebene Frage (die letzte echte Frage vorher)
        vorher = next((a["frage"] for a in reversed(AUFRUFE[:-1]) if not a["frage"].startswith("[")), "")
        if "tcp" in vorher.lower():
            return _t(TCP)
        return _t("Sonnenlicht enthält alle Farben. Die Luft streut das blaue Licht viel stärker als das rote. "
                  "Darum sieht der Himmel blau aus. Am Abend ist der Weg durch die Luft länger, dann kommt vor "
                  "allem das Rote an.")
    for muster, bedingung, schritte in REGELN:
        if bedingung.get("vorspann") and not (vorspann and modell == config.GEHIRNE["schnell"]):
            continue
        treffer = re.search(muster, klein)
        if treffer:
            if schritte and schritte[0] == ("satz",):
                return _t(re.search(muster, frage, re.IGNORECASE).group("satz"))
            return schritte
    return _t("Das ist eine Testantwort.")


def fragen(text: str, modell: str) -> Iterator[str]:
    frage, vorspann = _frage(text)
    AUFRUFE.append({"modell": modell, "frage": frage, "zeit": time.time()})
    schritte = _antwort(frage, vorspann, modell)
    time.sleep(DENKZEIT.get(modell, 0.7))
    for schritt in schritte:
        art = schritt[0]
        if art == "warten":
            time.sleep(schritt[1])
        elif art == "fehler":
            raise RuntimeError(FEHLER.get(schritt[1], schritt[1]))
        elif art == "werkzeug":
            _, name, eingaben, dauer = schritt
            if _bei_werkzeug is not None:
                _bei_werkzeug(name, dict(eingaben))
            time.sleep(dauer)
        elif art == "text":
            # wie das echte Claude: in kleinen Stuecken, Woerter mit ihrem Leerzeichen
            for stueck in re.findall(r"\S+\s*|\s+", schritt[1]):
                yield stueck
                time.sleep(STUECK_S)


# ---------------------------------------------------------------- Gedaechtnis-Schreiber

def _heute() -> str:
    return time.strftime("%Y-%m-%d")


def _uebersicht(gd: Path, no: Path) -> None:
    zeilen = ["# Übersicht", "", "Eine Zeile pro Datei: [[name]] (Pfad): was drinsteht.", ""]
    for basis, vorne in ((gd, ""), (no, "notizen/")):
        for p in sorted(basis.rglob("*.md")):
            if p.name == "uebersicht.md":
                continue
            titel = next((z[2:].strip() for z in p.read_text(encoding="utf-8").splitlines() if z.startswith("# ")), p.stem)
            zeilen.append(f"- [[{p.stem}]] ({vorne}{p.relative_to(basis).as_posix()}): {titel}")
    (gd / "uebersicht.md").write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def schreiben(auftrag: str) -> tuple[str, str | None]:
    """Spielt den Gedaechtnis-Schreiber: "Merk dir, dass X" kommt nach ich.md, "Notier dir: X" in die Notizen,
    "Vergiss X" streicht die Zeilen mit dem letzten Wort, "Streich den Termin" ist eine Rueckfrage."""
    SCHREIBER_AUFRUFE.append(auftrag)
    time.sleep(SCHREIBER_S)
    gd, no = Path(config.GEDAECHTNIS_ORDNER), Path(config.NOTIZEN_ORDNER)
    gd.mkdir(parents=True, exist_ok=True)
    no.mkdir(parents=True, exist_ok=True)
    treffer = re.search(r"Neu sagte der Nutzer:\n<<<\n(.*)\n>>>", auftrag, re.S)
    if not treffer:                                  # Auftrag Uebersicht
        _uebersicht(gd, no)
        return "Übersicht nachgeführt", None
    worte = treffer.group(1).strip()
    m = re.match(r"(?i)(merk dir|speicher dir)[,:]?\s*(bitte\s*)?(dass\s*)?(?P<was>.+?)\.?$", worte)
    n = re.match(r"(?i)notier dir[,:]?\s*(?P<was>.+?)\.?$", worte)
    v = re.match(r"(?i)vergiss\s+(?P<was>.+?)\.?$", worte)
    if re.search(r"(?i)streich den termin", worte):
        return "RÜCKFRAGE: Welchen Termin soll ich streichen?", None
    if m:
        datei, titel = gd / "ich.md", "# Ich"
        zeile = f"- {m.group('was')[0].upper()}{m.group('was')[1:]} (Stand: {_heute()})"
    elif n:
        datei, titel = no / "ideen.md", "# Ideen"
        zeile = f"- {n.group('was')} (Stand: {_heute()})"
    elif v:
        wort = v.group("was").split()[-1].lower()
        geaendert = []
        for p in list(gd.rglob("*.md")) + list(no.rglob("*.md")):
            if p.name in ("uebersicht.md", "verhalten.md"):
                continue
            alt = p.read_text(encoding="utf-8").splitlines()
            neu = [z for z in alt if not (z.startswith("-") and wort[:6] in z.lower())]
            if neu != alt:
                p.write_text("\n".join(neu) + "\n", encoding="utf-8")
                geaendert.append(p.name)
        _uebersicht(gd, no)
        return (f"gestrichen in {', '.join(geaendert)}" if geaendert else "nichts"), None
    else:
        return "nichts", None
    alt = datei.read_text(encoding="utf-8") if datei.exists() else f"{titel}\n\n"
    datei.write_text(alt.rstrip("\n") + "\n" + zeile + "\n", encoding="utf-8")
    _uebersicht(gd, no)
    return f"eingetragen in {datei.name}", None
