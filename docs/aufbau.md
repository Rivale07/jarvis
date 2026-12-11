# Aufbau von Jarvis

Stand: 2026-12-07 (Runde 6k). Wie die Teile zusammenhängen, welche Zustände es gibt und wie sie wechseln.
Entscheidungen und ihre Gründe stehen in `docs/entscheidungen.md`, der Fahrplan in `docs/plan.md`.

## Dateien

### Ablauf (seit 6k aus dem alten `main.py`)

| Datei | Aufgabe |
|---|---|
| `backend/main.py` | Einstieg. Start, Wächter (startet nach einem Absturz neu), Beenden, lädt beim Start alles (`dienst`) |
| `backend/ablauf.py` | Der eine zentrale Zustand mit der Liste der erlaubten Wechsel. Dazu `Abbruch`: ob und warum eine Antwort abgebrochen wurde |
| `backend/gespraech.py` | Ein Gespräch über mehrere Runden: zuhören, erkennen, antworten lassen, Folgefrage. Dazu die Auslöser (Wake Word, Taste, Fenster), Pausieren, die Verbindung zum Fenster, der Mikro-Wächter und die Meldungen des Gedächtnis-Schreibers |
| `backend/antworten.py` | Eine Antwort: Claude fragen, Text ins Fenster, Satz für Satz vorlesen, dabei mithören (Unterbrechen, Stoppwort), Suche ansagen, Zeichen `[ABGABE]`, `[RUHE]`, `[MERKEN]` erkennen. Merkt sich nach einem Abbruch, was Oliver wirklich gehört hat (Hinweise), und die letzte gesprochene Antwort |
| `backend/hoeren.py` | Aufnehmen mit wacher Grafikkarte, schlaueres Satzende, und den erkannten Text prüfen: nur der Name? ein Stoppwort? |
| `backend/fenster.py` | Nachrichten an alle offenen Fenster, Zustand zeigen (Tray und Fenster), Ereignisse, Hilfen zwischen den Fäden |

### Bausteine (feste Schnittstellen in `__init__.py`)

| Ordner | Aufgabe |
|---|---|
| `backend/audio/` | Mikro, Sprachfilter, Ende vom Reden erkennen |
| `backend/stt/` | Sprache zu Text (faster-whisper, lokal) |
| `backend/tts/` | Text zu Sprache (Piper, Stimme Thorsten), Aussprache-Wörterbuch |
| `backend/wakeword/` | "Hey Jarvis" (openWakeWord) |
| `backend/brain/` | Das Gehirn: Claude Code ohne Fenster über das Abo, ein Prozess für Haiku und Sonnet (und Opus, nur wenn in der App gewählt, nie aufgewärmt). `wahl.py` wählt, wer zuerst antwortet, oder nimmt das von Hand gewählte Modell |
| `backend/werkzeuge/` | Eigene Werkzeuge für Claude (Wetter), als kleiner MCP Server |

### Übrige

| Datei | Aufgabe |
|---|---|
| `backend/config.py` | Alle Einstellungen. Welches Modell läuft, steht nur hier |
| `backend/persona.py` | Systemprompt: `privat/persona.md` plus feste technische Hinweise |
| `backend/gedaechtnis.py` | Gedächtnis: liest `privat/gedaechtnis/` und `privat/notizen/` für jede Frage, der Schreiber (eigener Sonnet-Lauf) ändert sie |
| `backend/vorlesen.py` | Satz-Sammler und Vorleser (eigener Faden für die Stimme) |
| `backend/protokoll.py` | Ablaufprotokoll, eine Datei pro Tag in `data/protokoll/` (im Test `data/test_protokoll/`) |
| `backend/tray.py` | Symbol neben der Uhr mit Menü |
| `backend/logdatei.py` | `data/logs/jarvis.log`, wenn Jarvis ohne Konsole läuft |
| `ui/` | Die Oberfläche der App (HTML/JS), bekommt alles über WebSocket (siehe "Die App") |
| `scripts/ablauf_test.py` | Der Ablauftest: spricht mit einer Teststimme und prüft Fenster und Protokoll. Drei Stufen (9b): A Mechanik mit dem Testgehirn, B Grundfälle echt, C Modellverhalten nach Gruppen |
| `backend/brain/test.py` | Das Testgehirn (9b): spielt Claude und den Gedächtnis-Schreiber nach, ohne Abo. `config.BRAIN_BACKEND = "test"` |
| `scripts/ansicht_test.py` | Test der Ansichten (Stufe A, Fall `ansichten`): echte App mit falschem Jarvis, prüft alle Ansichten bei mehreren Grössen und Schriften, Fenster, X, Bildrate |
| `backend/grafikkarte.py` | Last der Grafikkarte pro Programm (Windows Leistungsindikatoren), eigene Last zählt nicht. Spiel-Wächter |
| `backend/claude_status.py` | Limit und abgelaufene Anmeldung aus den Fehlermeldungen von Claude, Ablaufdatum der Anmeldung |
| `backend/fassungen.py` | Änderungen am Gedächtnis mit vorher und nachher, alte Fassungen in `privat/fassungen/`, Rückgängig |

Wer wen benutzt (ohne die Bausteine):

```
main ──> gespraech ──> antworten ──> hoeren
  │          │             │
  └──────────┴─────────────┴──> fenster ──> ablauf
```

`ablauf` und `fenster` kennen niemanden von oben, so gibt es keine Kreise.

## Fäden

- **Hauptfaden** (asyncio): Gespräch, Fenster, Tray-Anzeige. Nur hier wird angezeigt.
- **Antwort**: liest, was Claude schreibt (`asyncio.to_thread`).
- **Stimme**: der Vorleser spricht Satz für Satz.
- **Mithören**: während einer Antwort, erkennt Unterbrechen und Stoppwörter.
- **Wake Word**, **Taste**, **Tray**, **Gedächtnis-Schreiber**: je ein eigener Faden.

Aus einem anderen Faden wechselt der Zustand sofort (`fenster.zustand_aus_faden`). Nur das Anzeigen
geschieht danach im Hauptfaden.

## Zustände

| Zustand | Heisst | Statuszeile |
|---|---|---|
| `wartet` | Bereit, wartet auf einen Auslöser | Bereit. |
| `hoert` | Nimmt auf | Hoere zu ... |
| `folgefrage` | Nimmt auf, Folgefragen-Fenster nach einer Antwort (8 s) | Hoere noch zu ... |
| `erkennt` | Macht aus der Aufnahme Text | Erkenne ... |
| `denkt` | Claude ist gefragt, noch kein Ton | Denke ... (oder "Denkt gründlich (Sonnet) ...") |
| `sucht` | Claude benutzt ein Werkzeug (Websuche, Wetter) | Sucht im Netz ... |
| `spricht` | Der erste Satz ist zu hören | Spricht ... |
| `unterbrochen` | Antwort durch Wake Word, Taste oder Fenster abgebrochen | Unterbrochen. |
| `pausiert` | Zuhören pausiert (Tray, "Mikro stumm" in der App). Getippt geht weiter | Pausiert. |
| `kein_mikro` | Kein Mikro, Jarvis versucht es weiter | Kein Mikro gefunden. ... |

Während `hoert`, `folgefrage` und `erkennt` unterbricht ein Auslöser nichts (`ablauf.hoert_gerade()`).

## Erlaubte Wechsel

```
wartet ──Auslöser──> hoert ──geredet──> erkennt ──Frage──> denkt ──erster Ton──> spricht
   ^  └─getippt──────────────────────────────────────────>  │  ^                   │
   │                                                       Werkzeug│ fertig         │
   │                                                         v  │                   │
   │                                                        sucht ───erster Ton─────┘
   │
   │  Antwort fertig ──> folgefrage ──geredet──> erkennt ...   (nichts gesagt: wartet)
   │  Oliver redet in die Antwort ──> hoert                    (wird die neue Frage)
   │  Wake Word, Taste, Fenster ──> unterbrochen ──> hoert
   └── Stoppwort, Ruhe gewünscht, nichts gehört, Gespräch zu Ende
```

Die genaue Liste (Quelle ist `ERLAUBT` in `backend/ablauf.py`):

| Von | Nach |
|---|---|
| `wartet` | `hoert`, `denkt` |
| `hoert` | `erkennt`, `wartet` |
| `folgefrage` | `erkennt`, `wartet` |
| `erkennt` | `hoert` (nur "Jarvis" gesagt), `denkt`, `wartet` |
| `denkt` | `sucht`, `spricht`, `hoert`, `unterbrochen`, `folgefrage`, `wartet` |
| `sucht` | `denkt`, `spricht`, `hoert`, `unterbrochen`, `folgefrage`, `wartet` |
| `spricht` | `sucht`, `hoert`, `unterbrochen`, `folgefrage`, `wartet` |
| `unterbrochen` | `hoert`, `wartet` |
| `pausiert` | `wartet`, `hoert`, `denkt`, `erkennt`, `folgefrage` |
| `kein_mikro` | `wartet`, `hoert`, `denkt` |
| jeder | `pausiert`, `kein_mikro`, derselbe Zustand mit neuem Text |

Jeder Wechsel kommt mit Grund ins Ablaufprotokoll:
`Zustand: spricht → hoert, Grund: Oliver redet (unterbricht die Antwort)`.
Ein Wechsel, der nicht in der Liste steht, geschieht trotzdem, steht aber als `UNERLAUBTER Zustand: ...`
im Protokoll. So hängt Jarvis nie an einer Lücke in der Liste, und der Ablauftest zeigt sie.

### Späte Wechsel aus anderen Fäden

Der erste Ton, ein Werkzeug und die Abgabe an Sonnet melden sich aus anderen Fäden. Sie wechseln nur,
wenn Jarvis noch im passenden Zustand ist (`nur_aus`), Prüfen und Wechseln in einem Schritt:

| Ereignis | Nach | Nur aus |
|---|---|---|
| Erster Ton | `spricht` | `denkt` |
| Werkzeug beginnt | `sucht` | `denkt`, `spricht`, `sucht` |
| Werkzeug fertig | `spricht` oder `denkt` | `sucht` |
| Haiku gibt an Sonnet ab | `denkt` | `denkt` |

Redet Oliver schon (`hoert`), bleibt der Zustand. Im Protokoll steht dann
`Zustand bleibt hoert, spricht kommt zu spät`. Vorher konnte ein spätes "spricht" das "hoert" überschreiben.

## Ein Gespräch

1. **Auslöser** (`gespraech.ausloesen`): Wake Word, Taste oder Fenster. Wartet Jarvis, beginnt ein
   Gespräch. Antwortet er gerade, wird die Antwort abgebrochen und gleich zugehört.
2. **Zuhören** (`hoert`), dann **erkennen** (`erkennt`). Nur "Jarvis" gesagt: weiter zuhören.
   Ein Stoppwort: still, zurück zu `wartet`.
3. **Wahl** (`brain/wahl.py`): immer zuerst Haiku, der selbst an Sonnet abgeben darf (`[ABGABE]`).
   Ist noch eine abgebrochene Sonnet-Antwort offen, antwortet Sonnet direkt.
4. **Antwort** (`antworten.beantworten`): `denkt`, dann `spricht` beim ersten Ton, `sucht` bei einem Werkzeug.
   Währenddessen hört Jarvis mit.
5. **Ausgang** der Antwort, er bestimmt die nächste Runde:

| Ausgang | Was dann |
|---|---|
| `fertig` | Folgefragen-Fenster (`folgefrage`), dann `wartet` |
| `unterbrochen` | Wake Word, Taste, Fenster: `unterbrochen`, dann `hoert` |
| `("reden", Aufnahme)` | Oliver hat in die Antwort geredet: die Aufnahme ist die neue Frage |
| `("fortsetzung", Aufnahme)` | Oliver redete weiter, bevor Jarvis etwas sagte: beide Teile werden eine Frage |
| `still` | Stoppwort oder Ruhe gewünscht (`[RUHE]`): `wartet`, nichts mehr gesagt |
| `fehler` | Gespräch zu Ende |

### Abbruch einer Antwort

`ablauf.Abbruch` hält fest, ob und warum eine Antwort abgebrochen wurde. Der erste Grund kommt ins
Protokoll (`Antwort abgebrochen, Grund: reden`):

| Grund | Woher |
|---|---|
| `ausloeser` | Wake Word, Taste, Fenster oder Pausieren |
| `reden` | Oliver redet länger in die Antwort |
| `stoppwort` | "Stopp", "Sei still", ... während der Antwort |
| `stopp` | Esc oder Klick aufs Hologramm in der App (9a), wirkt wie das Stoppwort |

Getrennt davon bleiben die Zeichen von Claude: `[RUHE]` (Oliver will nur Ruhe) und `[MERKEN]` /
`[MERKEN ANTWORT]` (der Gedächtnis-Schreiber soll speichern, bei `[MERKEN ANTWORT]` bekommt er
Jarvis' letzte gesprochene Antwort als Daten).

### Nach einem Abbruch

`antworten` merkt sich, was Oliver wirklich gehört hat, und gibt es als Hintergrund bei den nächsten
zwei Fragen mit (höchstens zwei Hinweise gleichzeitig). Der nie gehörte Teil gilt als nie gesagt.

## Was das Fenster bekommt

Über WebSocket, an alle offenen Fenster: `zustand` (Zustand, Text), `status`, `ereignis`, `erkannt`,
`antwort_start`, `antwort_stueck`, `antwort_gehirn`, `antwort_zeit`, `antwort_unterbrochen`,
`antwort_verwerfen`, `zeiten`, `still`, `mikro`, `fehler`. Das Fenster schickt `zuhoeren`, `text`
und `pausieren`.

Neu seit 9a (die App):

| Nachricht | Inhalt |
|---|---|
| `satz` | Ein Satz ist ab `start` (Uhrzeit wie `time.time()`, schon mit der Verzögerung der Ausgabe) zu hören. `woerter`: `[{w, t}]`, Originalwort und Beginn in Sekunden (echte Zeiten von Piper). `dauer`, `zeiten_art` (`echt`, sonst `echt_verteilt` oder `geschaetzt`), `pegel` (Lautstärke der Stimme, 20 Werte pro Sekunde, 0 bis 100) |
| `antwort_start` | dazu `leise` |
| `antwort_unterbrochen` | dazu `angezeigt` (genau bis zum letzten gehörten Wort), `satz_nr`, `woerter` (so viele Wörter des angefangenen Satzes waren zu hören), `rest` (nie gesagt, die App zeigt ihn auf Klick) |
| `ereignis` | bei Werkzeugen dazu `werkzeug`: `netz`, `seite`, `wetter`, `gedaechtnis`, `anderes` (für die Chips) |
| `pegel` | Mikro beim Zuhören, etwa 12 Mal pro Sekunde, Effektivwert 0 bis 1 |
| `pausiert` | Mikro stumm an oder aus (gleich wie Pausieren im Tray) |
| `grafik` | Grafikkarte beschäftigt (Spiel), das Hologramm schläft |
| `einstellungen`, `einstellung_ok` | alle Einstellungen mit Grenzen, Antwort auf eine Änderung |
| `editor_liste`, `editor_datei`, `editor_gespeichert` | Editor für Persona, Gedächtnis, Notizen |
| `gehirn_neustart` | Persona geändert, Gehirn startet im nächsten ruhigen Moment neu |
| `quelle` (9b) | Geöffnete Seite der Websuche: `url`, `titel` |
| `gemerkt` (9b) | Änderung am Gedächtnis, erst nach dem Speichern: `id`, `zeit`, `wer` (Schreiber, Editor), `nr` (zu welcher Antwort), `dateien` mit `vorher` und `nachher`, `letzte` |
| `rueckgaengig_ok`, `rueckgaengig_gemacht` (9b) | Antwort auf `rueckgaengig` (an den Fragenden), dann an alle |
| `claude_status` (9b) | `art` (`limit`, `anmeldung` oder leer), `text`, `wann`, `anleitung`, `bald` (Anmeldung läuft bald ab) |

Die App schickt dazu: `text` mit `leise` und `modell` (`auto`, `haiku`, `sonnet`, `opus`), `stopp` (Esc, Klick
beim Sprechen), `einstellungen`, `einstellung`, `editor_liste`, `editor_lesen`, `editor_speichern`,
`protokoll_live`, `beenden`, `sichtbar`, seit 9b `rueckgaengig` (mit `id`) und `claude_status`. Die Steuerverbindung der App (Python Seite) meldet sich mit
`hallo` (Rolle `app`) und bekommt `app` Befehle: `zeigen`, `verstecken`, `umschalten`.

## Die App (9a)

| Datei | Aufgabe |
|---|---|
| `backend/app.py` | Eigener Prozess mit pywebview (WebView2). Ein rahmenloses Fenster, zwei Ansichten (gross, Leiste), Lage in `data/app_fenster.json`, Win+Shift+J über RegisterHotKey, Schliessen versteckt nur. Endet mit Jarvis. Alles, was das Fenster ändert, läuft im Faden des Fensters (`_im_faden`), sonst hängt die App |
| `backend/fensterrahmen.py` | (9b) Rand, Snap, Maximieren auf die Arbeitsfläche für das rahmenlose Fenster: kleine Fensterprozedur in C#, beim Start im Speicher übersetzt |
| `backend/app_dienst.py` | In Jarvis: startet und bewacht die App, Befehle an sie, Einstellungen, Editor, Pegel, Grafikkarte, Persona Neustart |
| `backend/einstellungen.py` | Einstellungen in `data/einstellungen.json` (nur Abweichungen), Standard in `config.EINSTELLUNGEN_STANDARD` |
| `ui/index.html`, `ui/app.js`, `ui/style.css` | Grosse Ansicht, Leiste, Rechtsklick Menü, Einstellungen, Editor. Läuft auch im Browser |
| `ui/hologramm.js` | Das Hologramm, 1:1 aus `docs/design/hologramm_vorlage.html`, nur angeschlossen (Zustand, Pegel, Wörter, Bildrate, Pause) |

Zustände im Hologramm: `wartet` Ruhe, `hoert` und `folgefrage` Hört zu (echter Pegel), `erkennt` und `denkt`
Denkt, `spricht` Spricht (Welle bei jedem echten Wort), `unterbrochen` kurz Hört zu, `kein_mikro` und ohne
Verbindung Kein Mikro, `sucht` Scanner, `pausiert` Gedimmt. Das Hologramm zeichnet nur in der grossen Ansicht,
wenn das Fenster sichtbar, nicht minimiert und nicht ganz verdeckt ist, die Einstellungsseite zu ist und kein
Spiel die Grafikkarte braucht. Eine Bildrate für Ruhe und Bewegung (0 = wie der Bildschirm).
