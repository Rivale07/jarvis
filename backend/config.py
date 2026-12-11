"""Alle Einstellungen an einem Ort. Bausteine tauscht man hier, nicht im Code."""

# Audio
SAMPLERATE = 16000
MIKRO_GERAET = None          # None = Standardgeraet von Windows

MIKRO_STILL_S = 3           # kommt so lange kein Ton vom Mikro, gilt es als weg (Headset abgesteckt)
MIKRO_PRUEFEN_S = 1          # so oft wird geprueft, ob das Mikro (wieder) da ist und welches laeuft
PROTOKOLL_ORDNER = __import__("pathlib").Path(__file__).resolve().parent.parent / "data" / "protokoll"   # eine Datei pro Tag, nie im Repo
PROTOKOLL_TAGE = 90          # aeltere Tage werden beim Start geloescht (9a: mindestens 90, Olivers Vorgabe)
PROTOKOLL_TAGE_MIN = 90      # weniger laesst auch die Einstellung nicht zu
PROTOKOLL_AN = True          # der Ablauftest schreibt in einen eigenen Ordner
LOG_GRENZE_MB = 5           # data/logs/jarvis.log wird ab dieser Groesse zu jarvis.log.1, eine alte Datei bleibt
MIKRO_NEU_VERSUCH_S = 0.5   # faellt das Mikro beim Zuhoeren weg, so schnell wird neu versucht (Wake Word, Unterbrechen)

# Ende vom Reden erkennen
STILLE_MS = 900              # so lange Pause, dann gilt der Satz als fertig (700 schnitt Denkpausen ab)
# Schlaueres Ende (Wunsch Oliver 2026-11-30): Nach einer kurzen Pause schon probeweise erkennen.
# Klingt der Text fertig, sofort antworten. Endet er offen ("kannst du mir", "und", ohne
# Satzzeichen), bis zur langen Pause weiter aufnehmen. False: feste Pause STILLE_MS wie bisher.
SATZENDE_SCHLAU = True
SATZENDE_KURZ_S = 0.5
SATZENDE_LANG_S = 1.5
SATZENDE_SICHERHEIT = 0.8    # ist Whisper beim letzten Wort unsicherer, gilt der Satz als offen
# Endet der Text mit Punkt auf eines dieser Woerter, ist der Satz noch nicht fertig (Whisper
# setzt oft auch hinter halbe Saetze einen Punkt). Klein geschrieben. Bewusst ohne Woerter, mit
# denen ein Satz oft wirklich endet: Fuerwoerter ("das gefaellt mir"), Verbteile wie "an", "aus",
# "zu", "um" ("rechne das um"). Ohne Satzzeichen oder mit "..." gilt der Satz immer als offen,
# mit "?" oder "!" immer als fertig.
SATZENDE_OFFEN = [
    "und", "oder", "aber", "sondern", "denn", "dass", "weil", "wenn", "ob", "als", "wie", "was", "wo",
    "welche", "welcher", "welches", "also", "bzw", "beziehungsweise", "sowie", "damit", "obwohl",
    "der", "die", "den", "dem", "des", "eine", "einen", "einem", "einer", "mein", "meine",
    "meinen", "meinem", "dein", "deine", "deinen",
    "zum", "zur", "von", "vom", "für", "in", "im", "am", "über", "unter", "bei", "beim", "gegen",
    "ohne", "bis", "zwischen", "wegen",
    "kannst", "könntest", "kann", "würdest", "willst", "sollst", "soll",
    "ähm", "äh", "ehm", "hm", "hmm", "naja", "sag", "erklär",
    "stattdessen", "eigentlich", "nämlich", "zwar", "quasi", "irgendwie",
]
WARTEN_AUF_SPRACHE_S = 8     # kommt bis dahin nichts, wird abgebrochen
MAX_AUFNAHME_S = 30          # Sicherheitsgrenze fuer eine Aufnahme

# Unterbrechen durch Reden, waehrend Jarvis antwortet (Headset, das Mikro hoert Jarvis nicht)
UNTERBRECHEN_DURCH_REDEN = True
UNTERBRECHEN_HINWEIS_FRAGEN = 3   # so viele Fragen lang erfaehrt Claude, was von der unterbrochenen Antwort gehoert wurde
UNTERBRECHEN_AB_S = 0.5     # erst ab so viel Sprache, damit Husten nicht stoppt
STOPPWORT_AB_S = 0.15        # kuerzeres wird angehoert und nur bei "Stopp", "Ruhe" usw. still
# Nur fuer kurze Aeusserungen waehrend oder direkt nach einer Antwort. "Jarvis" steht mit drin,
# damit "Jarvis" allein nicht als "Chavez" erkannt wird und dann als Frage an Claude geht.
STOPPWORT_HINWEIS = "Stopp. Ruhe. Sei still. Halt. Hey Jarvis."
# Nach einer ganz gesprochenen Antwort so lange weiter zuhoeren, ohne Wake Word. 0 = aus
FOLGEFRAGE_S = 8
FOLGEFRAGE_AB_S = 0.3        # ohne Wake Word erst ab so viel Sprache, damit Raeuspern keine Frage wird
SPRACHE_SCHWELLE = 0.5       # ab dieser Sicherheit (0 bis 1) zaehlt es als Sprache

# Welche Umsetzung laeuft (Name der Datei im jeweiligen Ordner)
STT_BACKEND = "faster_whisper"
TTS_BACKEND = "piper"        # Hoertest 2026-11-16: Thorsten gewaehlt
BRAIN_BACKEND = "claude_code"

# Erkennung
from pathlib import Path as _Path
MODELL_ORDNER = _Path(__file__).resolve().parent.parent / "data" / "models" / "hf" / "hub"
STT_MODELL = "large-v3-turbo"
STT_GERAET = "cuda"          # "cpu" als Notloesung
STT_RECHENART = "float16"    # auf "cpu" waere "int8" passend
STT_SPRACHE = "de"
# Grafikkarte wach halten, solange geredet wird. Sonst schlaeft sie ein und
# das Erkennen dauert 0,5 statt 0,2 s. Test 2026-11-17: nur ein voller Auftrag
# pro Sekunde wirkt, kleinere nicht.
STT_WACH_HALTEN = True
STT_WACH_ABSTAND_S = 1.0
STT_WACH_NUR_UNTER_LAST = 30   # ist die Karte schon so beschaeftigt (Prozent, z. B. Spiel), nichts tun
STT_BEAM = 1                # Vergleich 2026-11-17: Beam 1 gleich gut wie Beam 5, etwas schneller
# Allgemeiner Hinweis an die Erkennung, worum es meistens geht.
# Bewusst nicht auf bestimmte Saetze zugeschnitten.
# Getestet am 2026-11-16: mit Hinweis 15 statt 17 wortgleich, er dichtete "Ich" an den Satzanfang. Darum aus.
STT_HINWEIS = ""
# Erfundene Saetze verwerfen (6i, Olivers Test: "Bis zum naechsten Mal." im Folgefragen Fenster, nie gesagt).
# Sprachfilter von faster-whisper: schneidet Abschnitte ohne Sprache weg, bevor Whisper etwas erfindet.
STT_SPRACHFILTER = True
STT_WIEDERHOLUNG_MAX = 2.4   # Whispers compression_ratio darueber: Segment wiederholt sich, gilt als erfunden
# Wortschatz (6h): seltene Woerter, die Whisper richtig schreiben soll. Dazu kommen die Namen aus dem
# Gedaechtnis (Dateien in personen/ und projekte/). Nur Wortschatz, keine Ausloeser.
# Probe 2026-12-03: "Notier dir" statt "Notiert ihr", ein seltener Vorname richtig statt verhoert, lange Saetze unveraendert.
# 6i: Befehlswoerter (Merk dir, Notier dir, Vergiss, Streich) wieder raus: Whisper dichtete sie dazu ("Sei still"
# wurde "Streich"), und der Schreiber fuehrt jeden Auftrag aus. Verhoerte Befehle versteht er aus dem Zusammenhang.
STT_WORTSCHATZ = ["Jarvis"]
STT_WORTSCHATZ_AB_S = 1.5    # erst ab so langen Aufnahmen (mit Rand), kurze dichtet er sonst um

# Stimme
AUSGABE_STUMM = False        # nur fuer den Ablauftest: Jarvis "spricht" ohne Ton
TEST_STIMME = _Path(__file__).resolve().parent.parent / "data" / "models" / "piper" / "de_DE-kerstin-low.onnx"
TTS_STIMME =_Path(__file__).resolve().parent.parent / "data" / "models" / "piper" / "de_DE-thorsten-high.onnx"
# Aussprache Woerterbuch (z. B. "Huffman = Haffmen"), nur fuer die Stimme, gilt fuer jede Stimme
AUSSPRACHE_DATEI = _Path(__file__).resolve().parent.parent / "data" / "aussprache.txt"

# Gehirn
# Alle Gehirne mit Namen. 9a: Opus als drittes, nur wenn Oliver es fuer Getipptes waehlt (gleiche Persona,
# gleiche Werkzeuge wie Sonnet, gleicher Prozess). Hintergrundauftraege mit Opus kommen erst in Schritt 10.
GEHIRNE = {"schnell": "haiku", "stark": "sonnet", "gross": "opus"}
GEHIRN_STANDARD = "schnell"      # antwortet immer zuerst und darf abgeben
GEHIRN_MODELL = GEHIRNE[GEHIRN_STANDARD]   # Standardgehirn, mit ihm startet der Claude Prozess
# Aufwaermen beim Start: Runden pro Modell. Sonnet nur einmal, Opus nie (Limit).
AUFWAERM_RUNDEN = {"haiku": 2, "sonnet": 1, "opus": 0}
# Modellwahl in der App fuer Getipptes: Name dort -> Gehirn hier. "auto" ist die normale Wahl (wahl.py)
MODELLWAHL = {"haiku": "schnell", "sonnet": "stark", "opus": "gross"}

# Wahl des Gehirns (brain/wahl.py): seit 6h ohne Stichwortregeln. Haiku antwortet zuerst und entscheidet
# selbst (Systemprompt, persona.py). Der Code erkennt nur die Zeichen am Anfang seiner Antwort.
ABGABE_ZEICHEN = "[ABGABE]"                 # Haiku gibt an Sonnet ab
RUHE_ZEICHEN = "[RUHE]"                     # Oliver will nur Ruhe: Jarvis sagt gar nichts, zurueck ins Warten
MERKEN_ZEICHEN = "[MERKEN]"                 # etwas soll ins Gedaechtnis: nur dann laeuft der Schreiber (6i)
# Wie [MERKEN], aber Oliver meint ausdruecklich, was Jarvis gerade gesagt hat ("merk dir das"). Dann bekommt
# der Schreiber zusaetzlich Jarvis' letzte wirklich gesprochene Antwort, markiert als Daten (6j)
MERKEN_ANTWORT_ZEICHEN = "[MERKEN ANTWORT]"
ABGABE_VORSPANN = "[Schnelles Gehirn]"      # steht vor jeder Frage, die Haiku abgeben darf
ABGABE_NACHRICHT = ("[Übergabe: Das schnelle Gehirn hat dir die letzte Frage des Nutzers abgegeben. "
                    "Beantworte sie jetzt selbst, so gründlich, wie sie es braucht. Erwähne die Übergabe nicht.]")
# Nach einer ganz gehoerten Antwort ab so vielen Zeichen gelten alte Hinweise zum Abbrechen nicht mehr
# (z. B. nach der Fortsetzung). Kurze wie "Madrid." lassen sie stehen, fuer "Wo warst du stehen geblieben?"
HINWEIS_WEG_AB_ZEICHEN = 400

# Werkzeuge fuers Gehirn, fuer beide Modelle. Nur lesend: suchen, Seiten lesen, Wetter. Sonst nichts.
GEHIRN_WERKZEUGE = ["WebSearch", "WebFetch"]          # eingebaute von Claude Code, ohne Rueckfrage erlaubt
# Lesen im Gedaechtnis: eingebaut, aber NICHT pauschal erlaubt. Ohne Rueckfrage geht es nur in den
# Arbeitsordnern (Gedaechtnis und Notizen), alles andere wird abgelehnt (Probe 2026-12-02)
GEHIRN_LESE_WERKZEUGE = ["Read", "Grep", "Glob"]
GEHIRN_EIGENE_WERKZEUGE = ["mcp__jarvis__wetter"]      # aus backend/werkzeuge/mcp_server.py
WETTER_ORT = "St. Gallen"       # gilt, wenn bei einer Wetterfrage kein Ort genannt wird
SUCHE_NOTSATZ_AB_S = 1.0      # sucht er so lange, ohne dass etwas gesprochen wird, sagt er kurz etwas
SUCHE_WOERTER = ["Ich schau kurz nach.", "Moment, ich such das kurz.", "Ich schau mal im Netz."]
# Gedaechtnis (Schritt 8b, backend/gedaechtnis.py): Textdateien, die Oliver auch selbst aendern kann.
# Das antwortende Claude liest dort (nur dort), geschrieben wird von einem eigenen Durchgang mit Sonnet.
GEDAECHTNIS_ORDNER = _Path(__file__).resolve().parent.parent / "privat" / "gedaechtnis"
NOTIZEN_ORDNER = _Path(__file__).resolve().parent.parent / "privat" / "notizen"
GEDAECHTNIS_SCHREIBER = GEHIRNE["stark"]     # Sonnet: zuverlaessiger als Haiku, das Limit ist es wert
GEDAECHTNIS_SCHREIBEN = True    # nach jeder Frage im Hintergrund speichern (der Ablauftest schaltet es nur gezielt ein)
GEDAECHTNIS_KONTEXT = True      # Uebersicht und Verhaltensregeln gehen bei jeder Frage mit
# Persona von Jarvis, reiner Text. Wird beim Start eingelesen und ist der Systemprompt.
# Fehlt sie, laeuft ein kurzer Standard aus backend/persona.py.
PERSONA_DATEI = _Path(__file__).resolve().parent.parent / "privat" / "persona.md"
# 9b: vorherige Fassungen von Gedaechtnis und Notizen fuer "Rueckgaengig" (backend/fassungen.py), nie im Repository
FASSUNGEN_ORDNER = _Path(__file__).resolve().parent.parent / "privat" / "fassungen"
FASSUNGEN_PRO_DATEI = 20

# Wake Word "Hey Jarvis"
WAKEWORD_AN = True
WAKEWORD_BACKEND = "openwakeword"
WAKEWORD_ORDNER = _Path(__file__).resolve().parent.parent / "data" / "models" / "openwakeword"
WAKEWORD_MODELL = "hey_jarvis_v0.1.onnx"
WAKEWORD_SCHWELLE = 0.9      # Treffer Test 2026-11-23: fast alle Werte 0,99 bis 1,00
WAKEWORD_VORLAUF_S = 0.6     # so viel vor dem Erkennen kommt in die Aufnahme (erstes Wort direkt nach "Jarvis")

# Taste, die ueberall funktioniert, auch wenn das Fenster nicht vorne ist.
# Strg+Leertaste ist in VS Code und von Windows schon belegt.
TASTE_ZUHOEREN = "ctrl+alt+j"

# Fenster
WS_HOST = "127.0.0.1"
WS_PORT = 8765

# App (Schritt 9): eigener kleiner Prozess mit pywebview (Edge WebView2), siehe backend/app.py
APP_AN = True                 # Jarvis startet die App mit (der Ablauftest nicht)
APP_DATEN = _Path(__file__).resolve().parent.parent / "data" / "app_webview"   # Zwischenspeicher von WebView2, auf D
APP_FENSTER_DATEI = _Path(__file__).resolve().parent.parent / "data" / "app_fenster.json"  # Groesse und Ort der Ansichten
GPU_PRUEFEN_S = 5             # so oft wird in Ruhe geschaut, ob die Grafikkarte beschaeftigt ist (Spiel)
GPU_BESCHAEFTIGT_AB = 30      # Prozent, gleiche Grenze wie STT_WACH_NUR_UNTER_LAST: dann schlaeft das Hologramm
PEGEL_ALLE_S = 0.08           # so oft geht der Mikro Pegel beim Zuhoeren an die App

# Einstellungen aus der App (backend/einstellungen.py). Hier nur die Standardwerte, was Oliver aendert,
# steht in EINSTELLUNGEN_DATEI (nie im Repository).
EINSTELLUNGEN_DATEI = _Path(__file__).resolve().parent.parent / "data" / "einstellungen.json"
EINSTELLUNGEN_STANDARD = {
    # App
    "startansicht": "tray",        # "tray" (nur das Symbol), "gross" oder "leiste"
    "leiste_oben": True,           # kompakte Leiste immer oben
    "getippt_leise": True,         # getippte Fragen nur als Text, ohne Stimme und ohne Folgefrage
    "hologramm": True,
    "fps": 60,                     # Bilder pro Sekunde, immer gleich (9b: in Ruhe nicht weniger, das ruckelte).
                                   # 0 = wie der Bildschirm (die Vorlage lief mit der Bildschirmrate)
    "schriftgroesse": 100,         # Prozent
    "taste_app": "win+shift+j",    # App zeigen und verstecken (geprueft 2026-12-09: frei)
    "taste_zuhoeren": TASTE_ZUHOEREN,
    # Jarvis
    "wakeword": True,
    "folgefrage_s": FOLGEFRAGE_S,
    "modell_getippt": "auto",      # auto, haiku, sonnet, opus. Gesprochenes ist immer auto
    "stimme_tempo": 1.0,
    "stimme_lautstaerke": 1.0,
    "autostart": True,
    "protokoll_tage": PROTOKOLL_TAGE,
    # 9b: die Varianten fuer "sucht" und "pausiert" sind fest (A: Scanner, A: Gedimmt), Olivers Wahl
}
