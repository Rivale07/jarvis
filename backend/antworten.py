"""Eine Antwort (6k aus main.py): das Gehirn fragen, den Text zeigen und Satz fuer Satz vorlesen,
waehrenddessen mithoeren (Unterbrechen, Stoppwort), Werkzeuge anzeigen, die Zeichen [ABGABE], [RUHE],
[MERKEN] erkennen. Merkt sich nach einem Abbruch, was wirklich gehoert wurde (Hinweise), und die
letzte gesprochene Antwort (fuer "Merk dir das")."""

import asyncio
import json
import re
import threading
import time
from contextlib import closing
from pathlib import Path

from backend import ablauf, audio, brain, claude_status, config, gedaechtnis, hoeren, protokoll, stt, tts
from backend.brain.wahl import ABGABE_GRUND, Wahl
from backend.fenster import aus_faden, ereignis, senden, zustand, zustand_aus_faden
from backend.vorlesen import SatzSammler, Vorleser

PROTOKOLL = Path(__file__).resolve().parent.parent / "data" / "logs" / "zeiten_2.csv"

unterbrechen_jetzt = None    # waehrend einer Antwort: stoppt Claude und Stimme (fuer die Ausloeser)
# Nach einem Unterbrechen: Hintergrund, der unsichtbar mit den naechsten Fragen an Claude geht.
# Eine Liste, damit ein zweites Unterbrechen den ersten Hinweis nicht ueberschreibt
# (Fehler 2026-11-30: der Hinweis zu TCP ging so verloren). Je Eintrag: text, rest (Fragen)
_hinweise: list[dict] = []
_HINWEISE_MAX = 2
_letzte_antwort = ""         # die letzte Antwort, die Jarvis wirklich gesprochen hat (ganze Saetze, 6j)
_suchwoerter: list = []      # fertige Toene fuer "Ich schau kurz nach.", beim Start erzeugt
_such_nr = 0
_werkzeug_ziel = None        # die laufende Antwort will wissen, wenn Claude ein Werkzeug benutzt


def werkzeug_benutzt(name: str, eingabe: dict) -> None:
    """Vom Gehirn gemeldet (Faden der Antwort), weiter an die laufende Antwort."""
    ziel = _werkzeug_ziel
    if ziel is not None:
        ziel(name, eingabe)


def sonnet_offen() -> bool:
    """True, solange ein Hinweis zu einer abgebrochenen Sonnet-Antwort offen ist. Dann antwortet
    Sonnet direkt (6j, brain/wahl.py)."""
    return any(h.get("gehirn") == "stark" for h in _hinweise)


# ---------------------------------------------------------------- Zeiten

def abschnitt(marken: dict, von: str, bis: str) -> float | None:
    if marken.get(von) is None or marken.get(bis) is None:
        return None
    return round(marken[bis] - marken[von], 2)


def _zeiten_auswerten(marken: dict) -> dict:
    """Macht aus den Zeitpunkten die Abschnitte bis zum ersten Ton."""
    start = "letztes_wort" if marken.get("letztes_wort") else "text_fertig"
    return {
        "pause": abschnitt(marken, "letztes_wort", "aufnahme_ende"),
        "erkennen": abschnitt(marken, "aufnahme_ende", "text_fertig"),
        "claude": abschnitt(marken, "text_fertig", "claude_erstes"),
        "satz": abschnitt(marken, "claude_erstes", "erster_satz_da"),
        "stimme": abschnitt(marken, "erster_satz_da", "erster_ton"),
        "gesamt": abschnitt(marken, start, "erster_ton"),
    }


def _zeiten_speichern(art: str, wahl: Wahl, text: str, abschnitte: dict) -> None:
    """Haengt eine Zeile an data/logs/zeiten_2.csv an, mit Gehirn und Grund der Wahl.
    (zeiten.csv ist die alte Datei ohne diese Spalten.)"""
    datei = PROTOKOLL
    neu = not datei.exists()
    datei.parent.mkdir(parents=True, exist_ok=True)
    with datei.open("a", encoding="utf-8") as f:
        if neu:
            f.write("zeit;art;gehirn;grund;" + ";".join(abschnitte) + ";text\n")
        werte = ";".join("" if w is None else f"{w:.2f}" for w in abschnitte.values())
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')};{art};{wahl.modell};{wahl.grund};"
                f"{werte};{text.replace(';', ',')}\n")



def _hinweis_text(frage: str, gesprochen: list[str], angefangen: str | None, ungehoert: str) -> str:
    """Hintergrund fuer Claude: was von einer abgebrochenen Antwort gehoert wurde und was nicht.

    Claude hat die Antwort oft schon viel weiter geschrieben, als vorgelesen wurde, und
    alles steht im Verlauf. Darum nennt der Hinweis ausdruecklich die Stelle, ab der nichts
    mehr gehoert wurde. Nur "gehoert wurde X" reichte nicht: Haiku hielt dann das Ende des
    geschriebenen Textes fuer die Stelle, wo es war (Test 2026-11-30, "Bei Fast Retransmit").
    Bewusst als Hintergrund formuliert, nicht als Auftrag: Ein Hinweis, der wie eine Aufgabe
    klingt, fuehrte zu "Wo ich stehen geblieben bin: ..." und Angeboten weiterzumachen.
    """
    # Seit 6j steht hier nichts mehr zur Abgabe. Solange ein Hinweis zu einer Sonnet-Antwort
    # offen ist, antwortet Sonnet direkt (brain/wahl.py), Haiku sieht ihn nie.
    teile = [f'[Hintergrund zu deiner Antwort auf "{frage}": Sie wurde beim Vorlesen abgebrochen.']
    if gesprochen:
        teile.append(f'Der Nutzer hat nur diesen Anfang gehört: "{" ".join(gesprochen)}"')
    if angefangen:
        teile.append(f'Mitten in diesem Satz wurde abgebrochen: "{angefangen}"')
    if not gesprochen and not angefangen:
        teile.append("Der Nutzer hat davon nichts gehört.")
    if ungehoert:
        kurz = ungehoert if len(ungehoert) <= 160 else ungehoert[:160].rsplit(" ", 1)[0] + " ..."
        teile.append(f'Nicht gehört hat er alles ab hier: "{kurz}" Das und alles danach gilt als nie gesagt.')
    else:
        teile.append("Alles danach gilt als nie gesagt.")
    stelle = angefangen or (gesprochen[-1] if gesprochen else None)
    if stelle:
        teile.append(f'Du warst also erst bei: "{stelle}"')
    # Kleinkram 6h: "Wo warst du stehen geblieben?" nannte manchmal Begriffe aus dem nicht gehoerten
    # Teil ("der Dreiwege-Handschlag kam bei dir nicht mehr an"). Auch das gilt als sagen.
    teile.append("Den nicht gehörten Teil erwähnst du in keiner Form, auch nicht als Vorschau, als "
                 "'kam nicht mehr an' oder als Aufzählung, was noch gefolgt wäre. Will er, dass du weitermachst, "
                 "mach genau dort weiter. Geht seine Nachricht um etwas anderes, ignoriere diesen Hintergrund. "
                 "Sprich nie über diesen Hintergrund selbst.]")
    return " ".join(teile)


_MERKEN_MUSTER = re.compile("|".join(re.escape(z) for z in (config.MERKEN_ANTWORT_ZEICHEN, config.MERKEN_ZEICHEN)),
                            re.IGNORECASE)


def merken_raus(text: str, gesehen: threading.Event,
                bezug: threading.Event | None = None) -> tuple[str, str]:
    """Nimmt die unsichtbaren Zeichen [MERKEN] und [MERKEN ANTWORT] aus dem Text (nie gesprochen, nie
    angezeigt) und setzt gesehen, bei [MERKEN ANTWORT] zusaetzlich bezug (6j: Oliver meint, was Jarvis
    gerade gesagt hat). Gibt (sauberer Text, angefangenes Zeichen am Ende) zurueck: "[MER" am Ende
    bleibt zurueck, bis das naechste Stueck zeigt, ob es ein Zeichen wird."""
    def weg(treffer: re.Match) -> str:
        gesehen.set()
        if bezug is not None and treffer.group(0).upper() == config.MERKEN_ANTWORT_ZEICHEN:
            bezug.set()
        return ""
    text = _MERKEN_MUSTER.sub(weg, text)
    i = text.rfind("[")
    if i >= 0 and any(z.startswith(text[i:].upper())
                      for z in (config.MERKEN_ZEICHEN, config.MERKEN_ANTWORT_ZEICHEN)):
        return text[:i], text[i:]
    return text, ""


def _unterbrochen_merken(vorleser: Vorleser, frage: str, ungehoert: str, wahl: Wahl) -> None:
    """Merkt sich fuer die naechsten Fragen, was von der Antwort wirklich zu hoeren war.

    Der Hinweis geht bei UNTERBRECHEN_HINWEIS_FRAGEN Fragen mit: Test 2026-11-23 zeigte,
    dass Claude ihn eine Frage spaeter schon nicht mehr beachtet. Ob Oliver "weiter" meint,
    erkennt Claude selbst (6h, vorher Muster). Das Gehirn wird mitgemerkt: Ist eine Antwort von
    Sonnet offen, antwortet Sonnet direkt (sonnet_offen, 6j).
    """
    global _hinweise
    hinweis = {"text": _hinweis_text(frage, vorleser.gesprochen, vorleser.angefangen, ungehoert),
               "rest": config.UNTERBRECHEN_HINWEIS_FRAGEN, "gehirn": wahl.gehirn}
    _hinweise = (_hinweise + [hinweis])[-_HINWEISE_MAX:]



def _seiten_titel(url: str) -> str:
    """Kurzer Name fuer eine Quelle: Domain ohne www, dazu der letzte Teil des Pfads, wenn er lesbar ist."""
    from urllib.parse import unquote, urlparse
    teile = urlparse(url)
    domain = teile.netloc.removeprefix("www.")
    pfad = [p for p in unquote(teile.path).split("/") if p]
    letzter = re.sub(r"\.(html?|php|aspx?)$", "", pfad[-1]) if pfad else ""
    letzter = re.sub(r"[-_]+", " ", letzter).strip()
    if letzter and not re.fullmatch(r"[\d\W]+|[0-9a-f]{8,}", letzter) and len(letzter) <= 60:
        return f"{domain} · {letzter}"
    return domain


# ---------------------------------------------------------------- Antworten

async def beantworten(text: str, marken: dict, wahl: Wahl, eigene_worte: bool = True, leise: bool = False):
    """Fragt das gewaehlte Gehirn, zeigt die Antwort Stueck fuer Stueck und liest sie Satz fuer Satz vor.

    leise (9a, "Getippt heisst leise"): nur als Text, ohne Stimme und ohne Mithoeren. Danach kein
    Folgefragen Fenster (entscheidet gespraech.py).

    Gibt zurueck, wie es ausging:
      "fertig"          ganz vorgelesen
      "unterbrochen"    durch Wake Word, Taste oder Fenster unterbrochen
      ("reden", pcm)    durch Reden unterbrochen, pcm ist das Gesagte
      "still"           Stoppwort, Stopp in der App (Esc, Klick) oder Ruhe gewuenscht
      "fehler"
    """
    global _hinweise, unterbrechen_jetzt
    global _werkzeug_ziel, _letzte_antwort
    loop = asyncio.get_running_loop()
    stuecke: asyncio.Queue = asyncio.Queue()
    sucht = threading.Event()        # Claude sucht gerade im Netz, seither kam kein Text
    suchen: list[str] = []           # Suchbegriffe (und gelesene Seiten) dieser Antwort

    def erster_ton():
        if not sucht.is_set():
            zustand_aus_faden("spricht", "erster Ton", nur_aus={"denkt"})

    def satz_zeigen(nr: int, satz: str, info: dict, start: float):
        """9a: Ein Satz ist ab start zu hoeren. Die App zeigt seine Woerter genau zu ihren Zeiten."""
        aus_faden(senden("satz", nr=nr, text=satz, start=start, **info))

    vorleser = Vorleser(bei_erstem_ton=erster_ton, bei_satz=satz_zeigen, leise=leise)
    sammler = SatzSammler()
    gegeben: list[str] = []          # alle Saetze, die an den Vorleser gingen
    abbruch = ablauf.Abbruch(protokoll.nummer())   # ob und warum die Antwort abgebrochen wurde (6k)
    ruhe = threading.Event()         # Claude hat [RUHE] geschrieben
    merken = threading.Event()       # Claude hat [MERKEN] gesetzt: der Schreiber soll laufen
    bezug = threading.Event()        # [MERKEN ANTWORT]: Oliver meint, was Jarvis gerade gesagt hat (6j)
    vorige = _letzte_antwort         # was Jarvis vor dieser Frage zuletzt wirklich gesprochen hat
    mit = list(_hinweise)
    # Hinweise gehen unsichtbar mit, das Fenster zeigt nur die Frage
    # Die Gedaechtnis Uebersicht geht bei jeder Frage mit, damit Claude weiss, wann er nachschauen soll
    frage = "\n".join([h["text"] for h in mit] + [k for k in (gedaechtnis.kontext(),) if k] + [text])
    for h in mit:
        kurz = h["text"] if len(h["text"]) <= 220 else h["text"][:220] + " …"
        protokoll.eintrag("Code", f"Hinweis mitgeschickt (noch {h['rest']} Fragen): {kurz}")
    for h in _hinweise:
        h["rest"] -= 1
    _hinweise = [h for h in _hinweise if h["rest"] > 0]

    def unterbrechen(grund: str = "ausloeser"):
        """Antwort abbrechen: Claude stoppt (lesen), die Stimme sofort. grund siehe ablauf.Abbruch."""
        abbruch.setzen(grund)
        vorleser.abbrechen()

    # Unterbrechen durch Reden: hoert waehrend der ganzen Antwort mit
    lauschen_ende = threading.Event()

    def reden_beginnt():
        # Zuerst der Zustand: ab jetzt nimmt Jarvis auf, ein Ausloeser unterbricht nichts mehr
        zustand_aus_faden("hoert", "Oliver redet (unterbricht die Antwort)")
        unterbrechen("reden")
        aus_faden(ereignis("unterbrechen", "Unterbrochen durch Reden"))

    def lauschen() -> bytes:
        """Hoert waehrend der Antwort mit.

        Langes Reden (ab UNTERBRECHEN_AB_S) macht sofort still und ist die neue Frage.
        Kurzes ("Stopp", aber auch Husten) wird erst angehoert: nur ein Stoppwort
        macht still, alles andere wird ignoriert.
        """
        def beginnt():
            # Redet Oliver, bevor Jarvis den ersten echten Satz sagt, faengt Jarvis nicht an (6h).
            # Wird es lang, ist es die Fortsetzung der Frage, sonst geht es danach normal weiter.
            if vorleser.erster_ton is None:
                vorleser.halten.set()

        try:
            while not lauschen_ende.is_set():
                try:
                    pcm = hoeren.aufnehmen_wach(None, config.STOPPWORT_AB_S, lauschen_ende, beginnt, 0.0,
                                          (config.UNTERBRECHEN_AB_S, reden_beginnt))
                except audio.MikroFehler:
                    # Mikro kurz weg (Headset ab und an): weiter versuchen, bis es wieder da ist.
                    # Vorher hoerte Jarvis bis zum Ende der Antwort nicht mehr mit (Olivers Test 6e).
                    lauschen_ende.wait(config.MIKRO_NEU_VERSUCH_S)
                    continue
                if not pcm or abbruch.wegen("reden"):
                    return pcm
                kurz = stt.erkennen_mit_hinweis(pcm, config.STOPPWORT_HINWEIS)
                if hoeren.ist_stoppwort(kurz):
                    unterbrechen("stoppwort")
                    aus_faden(ereignis("unterbrechen", f'Stoppwort "{kurz}"'))
                    return b""
                vorleser.halten.clear()        # nur ein Geraeusch: Jarvis darf jetzt reden
                aus_faden(ereignis("ignoriert", f'Kurz gehört und ignoriert: "{kurz}"'))
            return b""
        finally:
            vorleser.halten.clear()

    lauscher = None
    if config.UNTERBRECHEN_DURCH_REDEN and not leise:     # leise: keine Stimme, die man unterbrechen muesste
        lauscher = asyncio.create_task(asyncio.to_thread(lauschen))

    def werkzeug(name: str, eingabe: dict):
        """Claude benutzt ein Werkzeug (im Faden, der die Antwort liest)."""
        lange = name in ("WebSearch", "WebFetch")       # nur dort gibt es notfalls den festen Satz
        if name == "WebSearch":
            text = f"Sucht im Netz: {eingabe.get('query', '')}"
        elif name == "WebFetch":
            from urllib.parse import urlparse
            text = f"Liest im Netz: {urlparse(str(eingabe.get('url', ''))).netloc or eingabe.get('url', '')}"
        elif name == "mcp__jarvis__wetter":
            text = f"Fragt das Wetter ab: {eingabe.get('ort') or config.WETTER_ORT}"
        elif name in ("Read", "Grep", "Glob"):
            ziel = eingabe.get("file_path") or eingabe.get("pattern") or eingabe.get("path") or ""
            text = f"Schaut im Gedächtnis nach: {Path(str(ziel)).name or ziel}"
            # Im Protokoll alles, was er wollte (Pfad und Muster), damit Ablehnungen nachvollziehbar sind
            protokoll.eintrag(wahl.modell.capitalize(), f"{name} {json.dumps(eingabe, ensure_ascii=False)}")
        else:
            text = f"Werkzeug: {name}"
        suchen.append(text)
        marken.setdefault("suche_start", time.perf_counter())
        # Was Claude vor der Suche geschrieben hat ("Das muss ich nachschlagen."), gleich vorlesen.
        # Ohne Leerzeichen nach dem Punkt blieb es sonst bis nach der Suche liegen (Test 2026-12-01: 9 s still).
        for satz in sammler.dazu(" "):
            gegeben.append(satz)
            vorleser.satz(satz)
        loop.call_soon_threadsafe(stuecke.put_nowait, ("stueck", " "))
        sucht.set()
        zustand_aus_faden("sucht", f"Werkzeug {name}", text, nur_aus={"denkt", "spricht", "sucht"})
        # werkzeug (9a): kurze Art fuer die Chips in der App
        art = {"WebSearch": "netz", "WebFetch": "seite", "mcp__jarvis__wetter": "wetter",
               "Read": "gedaechtnis", "Grep": "gedaechtnis", "Glob": "gedaechtnis"}.get(name, "anderes")
        aus_faden(ereignis("suche", text, wer=wahl.modell.capitalize(), werkzeug=art))
        if name == "WebFetch":
            protokoll.eintrag(wahl.modell.capitalize(), f"Seite: {eingabe.get('url', '')}")
            # 9b: geoeffnete Seiten kommen klein unter die Antwort (Quellen), klickbar
            url = str(eingabe.get("url", ""))
            if url.startswith(("http://", "https://")):
                aus_faden(senden("quelle", url=url, titel=_seiten_titel(url)))
        # Claude sagt selbst an, was er macht (Systemprompt). Hat er vor dem ersten langen Werkzeug
        # nichts geschrieben, kommt als Notloesung der feste Satz ("Ich schau kurz nach.").
        if lange and "ansage" not in marken:
            marken["ansage"] = bool(gegeben)
            if not gegeben and _suchwoerter:
                threading.Timer(config.SUCHE_NOTSATZ_AB_S, suche_notsatz).start()

    def suche_notsatz():
        """Sucht er immer noch und kam seither nichts, sagt er kurz etwas ("Ich schau kurz nach.")."""
        global _such_nr
        if sucht.is_set() and not abbruch.ist():
            _such_nr = (_such_nr + 1) % len(_suchwoerter)
            vorleser.einschub(*_suchwoerter[_such_nr], config.SUCHE_WOERTER[_such_nr])
            marken["suche_notsatz"] = time.perf_counter()

    def verarbeiten(stueck):
        if sucht.is_set():
            # Suche vorbei, Claude schreibt wieder
            sucht.clear()
            marken["nach_werkzeug"] = time.perf_counter()
            zustand_aus_faden("spricht" if vorleser.erster_ton else "denkt", "Werkzeug fertig, Claude schreibt",
                               "Schreibt ..." if leise else None, nur_aus={"sucht"})
        if "claude_erstes" not in marken:
            marken["claude_erstes"] = time.perf_counter()
            if leise and stueck.strip():
                zustand_aus_faden("denkt", "Text kommt (leise)", "Schreibt ...", nur_aus={"denkt"})
        for satz in sammler.dazu(stueck):
            gegeben.append(satz)
            vorleser.satz(satz)
        loop.call_soon_threadsafe(stuecke.put_nowait, ("stueck", stueck))

    def lesen(antwort, darf_abgeben: bool) -> str | None:
        """Liest eine Antwort und gibt sie weiter. Gibt "abgabe" oder "ruhe" zurueck, wenn das
        Gehirn statt einer Antwort ein Zeichen geschrieben hat, sonst None.

        Der Anfang bleibt zurueck, bis klar ist, ob er ein Zeichen ist. So hoert Oliver bei einer
        Abgabe nichts von Haiku und bei [RUHE] gar nichts. Was die Zeichen bedeuten, entscheidet
        Claude (Systemprompt), der Code erkennt nur das Zeichen."""
        zeichen = {config.RUHE_ZEICHEN: "ruhe"}
        if darf_abgeben:
            zeichen[config.ABGABE_ZEICHEN] = "abgabe"
        wer = wahl.modell.capitalize()
        roh, offen, angefangen, geschrieben = "", True, "", []

        def weiter(text: str) -> None:
            if text:
                geschrieben.append(text)
                verarbeiten(text)

        ergebnis = None
        with closing(antwort):
            for stueck in antwort:
                if abbruch.ist():
                    break             # closing stoppt dabei auch Claude
                if offen:
                    # Anfang zurueckhalten, bis klar ist, ob er ein Zeichen ist
                    roh += stueck
                    sauber, angefangen = merken_raus(roh, merken, bezug)
                    kopf = sauber.lstrip()
                    treffer = next((art for z, art in zeichen.items()
                                    if kopf.upper().startswith(z) or kopf.upper().startswith(z.strip("[]"))), None)
                    if treffer:
                        ergebnis = treffer
                        break         # closing bricht den Rest ab
                    if not kopf or any(z.startswith(kopf.upper()) for z in zeichen):
                        continue      # koennte noch ein Zeichen werden
                    offen = False
                    weiter(sauber)
                    continue
                sauber, angefangen = merken_raus(angefangen + stueck, merken, bezug)
                weiter(sauber)
        if not ergebnis:
            if offen:
                sauber, angefangen = merken_raus(roh, merken, bezug)
                weiter(sauber)
            weiter(angefangen)        # ein angefangenes "[" am Ende war doch kein Zeichen
        if geschrieben:
            protokoll.eintrag(wer, f'Schrieb: "{"".join(geschrieben).strip()}"')
        if ergebnis:
            protokoll.eintrag(wer, {"abgabe": "[ABGABE] gibt an Sonnet ab",
                                    "ruhe": "[RUHE] Nutzer will nur Ruhe"}[ergebnis])
        if abbruch.ist():
            protokoll.eintrag(wer, "Antwort abgebrochen (unterbrochen)")
        return ergebnis

    def abgeben():
        """Haiku gibt ab: ab jetzt antwortet Sonnet, in derselben Antwort."""
        marken["abgabe"] = time.perf_counter()
        wahl.gehirn, wahl.grund, wahl.darf_abgeben = "stark", ABGABE_GRUND, False
        print(f"Gehirn: Haiku gibt an {wahl.modell.capitalize()} ab")
        zustand_aus_faden("denkt", "Haiku gibt an Sonnet ab", f"Denkt gründlich ({wahl.modell.capitalize()}) ...",
                           nur_aus={"denkt"})
        aus_faden(senden("antwort_gehirn", gehirn=wahl.modell.capitalize(), grund=wahl.grund))
        aus_faden(ereignis("gehirn", f"Haiku gibt an {wahl.modell.capitalize()} ab"))

    def arbeiten():
        # Das Gehirn liefert blockierend, darum in einem eigenen Faden.
        # Saetze gehen direkt von hier an den Vorleser, ohne Umweg.
        try:
            # Ist eine abgebrochene Sonnet-Antwort offen, antwortet Sonnet direkt (wahl.py, 6j). Der
            # Zusatz im Vorspann aus 6i ("antworte nur mit [ABGABE]") ist darum weg.
            erste = f"{config.ABGABE_VORSPANN}\n{frage}" if wahl.darf_abgeben else frage
            art = lesen(brain.fragen(erste, wahl.modell), wahl.darf_abgeben)
            if art == "abgabe" and not abbruch.ist():
                abgeben()
                art = lesen(brain.fragen(config.ABGABE_NACHRICHT, wahl.modell), False)
            if art == "ruhe":
                ruhe.set()            # Oliver will nur Ruhe: nichts sagen, zurueck ins Warten
            if not abbruch.ist():
                for satz in sammler.rest():
                    gegeben.append(satz)
                    vorleser.satz(satz)
            loop.call_soon_threadsafe(stuecke.put_nowait, ("ende", None))
        except Exception as fehler:
            protokoll.eintrag("Code", f"FEHLER beim Gehirn: {fehler}")
            status = claude_status.fehler(str(fehler))
            if status and status["sagen"] and not abbruch.ist():
                # 9b: Limit oder Anmeldung, beim ersten Mal ein fester Satz, lokal gesprochen (nicht von Claude)
                gegeben.append(status["satz"])
                vorleser.satz(status["satz"])
                if leise:
                    loop.call_soon_threadsafe(stuecke.put_nowait, ("stueck", status["satz"]))
                loop.call_soon_threadsafe(stuecke.put_nowait, ("status", None))
            else:
                loop.call_soon_threadsafe(stuecke.put_nowait, ("fehler", status["text"] if status else str(fehler)))
        finally:
            vorleser.ende()

    unterbrechen_jetzt = unterbrechen
    _werkzeug_ziel = werkzeug
    fehler = False
    try:
        if wahl.gehirn == "stark":
            await zustand("denkt", f"Frage an {wahl.modell.capitalize()}",
                           f"Denkt gründlich ({wahl.modell.capitalize()}) ...")
        else:
            await zustand("denkt", f"Frage an {wahl.modell.capitalize()}")
        await senden("antwort_start", gehirn=wahl.modell.capitalize(), grund=wahl.grund, leise=leise,
                     nr=protokoll.nummer())
        faden = asyncio.create_task(asyncio.to_thread(arbeiten))
        erstes = True
        while True:
            art, inhalt = await stuecke.get()
            if art == "stueck":
                if erstes:
                    erstes = False
                    await senden("antwort_zeit",
                                  sekunden=abschnitt(marken, "text_fertig", "claude_erstes"))
                await senden("antwort_stueck", text=inhalt)
            elif art == "ende":
                break
            elif art == "status":           # 9b: Limit oder Anmeldung, der Satz kommt ueber den Vorleser
                fehler = True
                break
            else:
                fehler = True
                await senden("fehler", text=inhalt)
                break
        await faden
        await asyncio.to_thread(vorleser.warten)
    finally:
        unterbrechen_jetzt = None
        _werkzeug_ziel = None
        sucht.clear()
        if not abbruch.wegen("reden"):
            lauschen_ende.set()
        pcm = await lauscher if lauscher else b""
        # Nur ganz gesprochene Saetze zaehlen als gesagt, fuer "Merk dir das" bei der naechsten Frage (6j)
        if vorleser.gesprochen:
            _letzte_antwort = " ".join(vorleser.gesprochen)

    def schreiber_geben() -> None:
        """Olivers Worte an das Gedaechtnis. Bei [MERKEN ANTWORT] dazu, was Jarvis davor gesagt hat."""
        if eigene_worte:
            gedaechtnis.gehoert(text, merken.is_set(), vorige if bezug.is_set() else None)

    if ruhe.is_set() and not pcm:
        await senden("antwort_verwerfen", frage_auch=False)     # keine leere Antwort im Fenster stehen lassen
        await ereignis("ruhe", "Ruhe gewünscht, Jarvis sagt nichts", wer=wahl.modell.capitalize())
        schreiber_geben()
        return "still"
    if abbruch.ist() or pcm:
        gehoert = " ".join(vorleser.gesprochen
                           + ([vorleser.angefangen + " ..."] if vorleser.angefangen else []))
        marken_reden = {"aufnahme_ende": time.perf_counter(), "letztes_wort": audio.zeit_letztes_wort}
        if pcm and not gehoert:
            # 6h: Weitergeredet, bevor Jarvis etwas gesagt hat.
            # Das ist keine neue Frage, sondern die Fortsetzung: beide Teile werden zu einer Frage.
            # Im Fenster verschwinden der erste Teil und die leere Antwort, die ganze Frage kommt gleich (6i).
            protokoll.eintrag("Code", "Weitergeredet, bevor Jarvis etwas gesagt hat: wird mit dem Rest eine Frage")
            await senden("antwort_verwerfen", frage_auch=True)
            return ("fortsetzung", pcm, marken_reden)
        # Was Claude geschrieben hat, aber nie zu hoeren war: ab dem ersten nicht gesprochenen Satz
        ab = len(vorleser.gesprochen) + (1 if vorleser.angefangen else 0)
        ungehoert = " ".join(gegeben[ab:] + [sammler.puffer.strip()]).strip()
        # 9a, fuer die App: genau bis zum letzten gehoerten Wort, der Rest erst auf Klick
        angefangen = (vorleser.angefangen or "").split()
        zu_hoeren = angefangen[:vorleser.angefangen_woerter]
        await senden("antwort_unterbrochen", text=gehoert,
                     angezeigt=" ".join(vorleser.gesprochen + ([" ".join(zu_hoeren)] if zu_hoeren else [])),
                     satz_nr=len(vorleser.gesprochen), woerter=len(zu_hoeren),
                     rest=" ".join(angefangen[len(zu_hoeren):] + ([ungehoert] if ungehoert else [])).strip())
        if ungehoert:
            protokoll.eintrag("Stimme", f'Nicht gesprochen: "{ungehoert}"', vorleser.nr)
        _unterbrochen_merken(vorleser, text, ungehoert, wahl)
        schreiber_geben()
        if abbruch.wegen("stoppwort") or abbruch.wegen("stopp"):
            return "still"
        if pcm:
            return ("reden", pcm, marken_reden)
        await zustand("unterbrochen", "Wake Word, Taste oder Fenster")
        return "unterbrochen"
    schreiber_geben()
    if fehler:
        return "fehler"
    claude_status.geklappt()
    if len(" ".join(gegeben)) >= config.HINWEIS_WEG_AB_ZEICHEN:
        # Eine lange, ganz gehoerte Antwort (z. B. die Fortsetzung): alte Hinweise zum Abbrechen stimmen nicht mehr
        _hinweise = []
    marken["erster_satz_da"] = vorleser.erster_satz_da
    marken["erster_ton"] = vorleser.erster_ton
    abschnitte = _zeiten_auswerten(marken)
    start = "letztes_wort" if marken.get("letztes_wort") else "text_fertig"
    await senden("zeiten", **abschnitte, suchen=suchen, ansage=marken.get("ansage"),
                  notsatz="suche_notsatz" in marken,
                  nach_werkzeug=abschnitt(marken, start, "nach_werkzeug"),
                  abgabe=abschnitt(marken, start, "abgabe"))
    art = "gesprochen" if marken.get("letztes_wort") else ("getippt leise" if leise else "getippt")
    _zeiten_speichern(art + (f" mit {len(suchen)} Suche(n)" if suchen else ""), wahl, text, abschnitte)
    return "fertig"



def notsaetze_erzeugen() -> None:
    """Erzeugt die Notsaetze fuer lange Suchen einmal beim Start, damit sie ohne Wartezeit kommen.
    (Das Fuellwort "Moment." fuer Sonnet ist seit 6i ganz weg, Olivers Wunsch.)"""
    _suchwoerter.clear()
    for wort in config.SUCHE_WOERTER:
        _suchwoerter.append(tts.erzeugen(wort))


