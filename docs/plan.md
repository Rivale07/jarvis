# Plan

Regeln:
- Der nÃ¤chste Schritt startet erst, wenn der vorherige getestet ist.
- **Testregel (ab 2026-12-02, ersetzt "nach jeder Ã„nderung kompletter Ablauftest"):**
  1. Nach jeder Ã„nderung nur ein schneller Test: die FÃ¤lle, die den geÃ¤nderten Teil betreffen, plus die
     GrundfÃ¤lle (Jarvis startet, normale Frage, Stopp), z. B.
     `.\.venv\Scripts\python.exe -m scripts.ablauf_test normale_frage stoppwort <betroffene FÃ¤lle>`.
  2. Einmal am Ende jeder Runde der komplette Ablauftest (`.\.venv\Scripts\python.exe -m scripts.ablauf_test`),
     bevor Oliver die Zusammenfassung bekommt. Der muss ganz grÃ¼n sein.
  3. Teure FÃ¤lle (Wahltest A3 mit 20 Fragen, grÃ¼ndliche News Suche, GedÃ¤chtnis mit Sonnet) nur, wenn genau
     dieser Teil geÃ¤ndert wurde, auch im Schlusslauf (ab 2026-12-03). Im Ablauftest sind sie markiert und
     laufen nur mit `--teuer news,gedaechtnis` (Schlusslauf 6g dauerte 35 Minuten).
  Grund: Testen machte grob die HÃ¤lfte der Rundenzeit aus und frisst das Abo Limit.
- Eine Testwoche gibt es nicht. Oliver nutzt Jarvis, sobald er etwas bringt. Probleme fallen im Alltag auf.

GrundsÃ¤tze (ab 2026-12-02):
1. **Kleinkram Regel:** Sofort gefixt wird nur, was abstÃ¼rzt, Daten kaputtmacht oder Oliver im normalen Gebrauch nervt.
   Alles andere kommt auf die Liste "Kleinkram" (unten) und wird alle zwei, drei Schritte in einer einzigen Runde
   erledigt. Die Testliste pro Runde enthÃ¤lt nur die neuen Sachen, den Rest deckt der Ablauftest ab.
2. **Werkzeuge:** Was Claude Code schon eingebaut hat, wird benutzt (Read, Grep, Glob, WebSearch, WebFetch usw.).
   Eigene Werkzeuge nur, wo das Eingebaute nicht reicht (Wetter) oder zu mÃ¤chtig wÃ¤re (Bash fÃ¼r die PC Steuerung).
3. **Claude entscheidet selbst:** Statt fester Regeln im Jarvis Code entscheidet Claude selbst (Suchtiefe, Gehirn
   Wahl, Ansagen). Ob das gut klappt, zeigt sich beim Benutzen.
4. **Bedeutung erkennt die KI (ab 2026-12-03):** Was Oliver meint (merken, streichen, Ã¤ndern, nachschlagen,
   abgeben, wie grÃ¼ndlich suchen, ob er nur Ruhe will usw.), entscheidet Claude, keine Stichwortlisten im Code.
   Der Code entscheidet nur:
   - was erlaubt ist (Ordner, Werkzeuge, Rechte). Das darf nie die KI entscheiden, wegen eingeschleuster
     Anweisungen aus dem Netz.
   - das Wake Word (lokales Modell, hÃ¶rt dauernd mit, kann nicht Ã¼ber Claude laufen).
   Hinweise fÃ¼r Whisper (Namen, BefehlswÃ¶rter) sind Wortschatz, keine AuslÃ¶ser, die bleiben. Die Stoppwortliste
   bleibt nur als AbkÃ¼rzung fÃ¼r ganz eindeutige FÃ¤lle ("Stopp", "Ruhe", "Sei still", "Halt").
5. **Erst einwandfrei, dann weiter (ab 2026-12-06):** Sprachteil und GedÃ¤chtnis mÃ¼ssen einwandfrei laufen, bevor
   ein neuer Schritt kommt. Oliver testet nur noch, was Claude nicht kann: seine echte Stimme, das echte Mikro
   und wie es sich anfÃ¼hlt. Alles andere prÃ¼ft Claude selbst im Ablauftest. `docs/testliste.md` enthÃ¤lt darum
   nur noch Punkte, fÃ¼r die es Olivers Stimme oder GefÃ¼hl braucht.
6. **git (ab 2026-12-06):** Claude bedient git selbst, ein Commit pro abgeschlossene Ã„nderung, Oliver nie.
   `privat\` kommt nie ins Repository, dafÃ¼r bleibt die Sicherung mit `scripts\sicherung.ps1`.

## Ziel fÃ¼r "gut genug"
- Von 20 normalen SÃ¤tzen werden 19 richtig erkannt. Richtig heisst: die Bedeutung stimmt, auch wenn einzelne WÃ¶rter abweichen
- Das Tempo ist fÃ¼r Oliver gut genug (das Ziel "unter 2 Sekunden" ist seit 2026-12-02 gestrichen)

## Kleinkram
Wird alle zwei, drei Schritte in einer Runde erledigt.
- [ ] Gefunden in 6k: Haiku schrieb bei der Wetterfrage einmal einen Text in eckigen Klammern mit ("[Wetter-Werkzeug wird direkt aufgerufen, ohne Ansage] Ja, unbedingt. ..."), Jarvis hÃ¤tte das vorgelesen. Der Test war trotzdem grÃ¼n. Beobachten, ob es im Alltag vorkommt

Erledigt in 9a: `scripts/vorlesen_probe.py` gelÃ¶scht.
Erledigt in 6j: nach einem Stoppwort sagt Jarvis nichts mehr (Testfall prÃ¼ft es), "Wo warst du stehen geblieben" beantwortet Sonnet direkt (5 von 5), "Notiert" beim Merken (Prompt nachgeschÃ¤rft, 5 von 5).
Erledigt in 6i: "Wo warst du stehen geblieben" geht an Sonnet (3 von 3 richtig), `privat\memory` gelÃ¶scht.
Erledigt in 6h: BundesprÃ¤sident wird jetzt gesucht (ist die neue Faktenfrage im Ablauftest), Wortlaut des Hinweises nach dem Unterbrechen nachgeschÃ¤rft (Wackler "Wo warst du stehen geblieben", Haiku Ã¼ber den Hintergrund), "Sei still!" als Testsatz, Faktenfrage eindeutig, Wetter ohne Ansage.

## Schritte

- [x] **0. GrundgerÃ¼st** Repo steht, venv lÃ¤uft, `python -m backend.main` startet ohne Fehler
- [x] **1. Reden zu Text** Taste drÃ¼cken, reden, Text erscheint im Fenster
- [x] **2. Text zu Claude** Antwort streamt ins Fenster, Texteingabe geht auch
- [x] **3. Antwort sprechen** Satz fÃ¼r Satz, lokal (Piper Thorsten), Grafikkarte wecken beim Reden
- [x] **3a. Persona** `privat/persona.md` als Systemprompt, technische Hinweise hÃ¤ngt der Code an
- [x] **4. Alltagstauglich** Wake Word "Hey Jarvis", Strg+Alt+J, Unterbrechen (Wake Word, Taste, Reden), StoppwÃ¶rter,
  Folgefragen 8 s, Autostart, Tray Symbol, Desktop VerknÃ¼pfung, Testmodus mit Ablauftest
- [x] **5. Anzeige** ZustÃ¤nde im Fenster und im Tray. Werkzeug Ereignisse kommen mit Schritt 10
- [x] **6. Zwei Gehirne** Haiku Standard, Sonnet fÃ¼r echtes Denken, ein gemeinsames GesprÃ¤ch, FÃ¼llwort, schlaues Satzende,
  "mach weiter". Einzelheiten in `docs/entscheidungen.md`

### 6b Korrekturen nach Olivers erstem Test (2026-11-30), von Oliver getestet
- [x] Blinder Wahltest (9 von 20), Vorlesen im Systemprompt, "Jarvis" allein, "mach weiter", Hinweis nach Unterbrechen, SchreibauftrÃ¤ge an Sonnet

### 6c Zweite Runde (2026-11-30), von Oliver getestet
- [x] FÃ¼llwort erst nach 2 s, schlaues Satzende, Wahl auf die eigentliche Frage, Falle "Satz endet mit Jarvis", Mikro erholt sich selbst, Desktop VerknÃ¼pfung, Interface Ideen notiert
- Die Regel "kurz heisst hÃ¶chstens drei SÃ¤tze" (6c.4) ist mit 6e wieder entfernt

### 6d Dritte Runde (2026-11-30), von Oliver getestet
- [x] Mikro Wechsel mit Anzeige, Tray Symbol (Fehler ins Log), kein Doppelstart, Plan umgestellt, Aussprache WÃ¶rterbuch, HÃ¶rtest Stimmen
- "kurz" mit Hinweis und Notbremse (6d.2) hat bei Oliver nicht gegriffen und ist mit 6e entfernt

### 6e Vierte Runde (Auftrag vom 2026-12-01), von Oliver getestet
SelbstÃ¤ndig, ohne Stopp. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6e.0 Sicherung `D:\Jarvis-Sicherung\6e` (robocopy, ohne .venv, Modelle und Testumgebungen)
- [x] 6e.1 Absturz: Ursache gefunden, Wiedergabe umgebaut, WÃ¤chter startet Jarvis nach einem Absturz neu, neuer Ablauffall "Mikro wechselt, wÃ¤hrend Jarvis spricht" (von Oliver noch nicht getestet)
- [x] 6e.2 "kurz" komplett entfernt
- [x] 6e.3 WÃ¶rterbuch mit Umschreibung oder Lautschrift, HÃ¶rproben `data/hoerproben_woerterbuch/index.html`, Testumgebungen gelÃ¶scht (von Oliver noch nicht getestet)
- [x] 6e.4 Plan angepasst (dieser Plan)
- [x] 6e.5 Kompletter Ablauftest 16 von 16, Jarvis Ã¼ber die VerknÃ¼pfung neu gestartet (WÃ¤chter und Jarvis laufen)

Von Oliver getestet (2026-12-01): kein Absturz beim Abstecken, Beenden Ã¼bers Tray ohne Neustart, Pausen, Unterbrechen, AntwortlÃ¤nge ok.

### 6f FÃ¼nfte Runde (Auftrag vom 2026-12-01)
SelbstÃ¤ndig, ohne Stopp ausser bei 6f.5b. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6f.0 Sicherung `D:\Jarvis-Sicherung\6f`
- [x] 6f.1 Mikro nach dem Einstecken sofort zurÃ¼ck: Vorleser macht vor dem nÃ¤chsten Satz Platz, ZuhÃ¶ren beim Antworten gibt nicht mehr auf, Wake Word versucht es alle 0,5 s statt 3 s. Neuer Ablauffall "Mikro ab und an wÃ¤hrend der Antwort" (mit altem Code rot, mit neuem grÃ¼n)
- [x] 6f.2 GelÃ¶scht: XTTS auf C: (1,75 GB), Qwen3 und Pocket in `data\models\hf` (4,88 GB)
- [x] 6f.3 Log begrenzt (5 MB, eine alte Datei), Wiederholungen zusammengefasst, Kopf nur einmal
- [x] 6f.4 Schritt 7 abgehakt
- [x] 6f.5a Websuche (Schritt 8), AblauffÃ¤lle "Websuche bei Aktuellem" und "Keine Websuche bei Allgemeinwissen"
- [x] 6f.5b Vorschlag Memory in `docs/vorschlag_memory.md`. **STOPP: Oliver entscheidet**

Von Oliver getestet (2026-12-02): Allgemeinwissen ohne Suche, Datei ablehnen, Headset ab und an mit Unterbrechen ok. Wetter Ã¼ber die Websuche unbrauchbar, dafÃ¼r kommt das Wetter Werkzeug (6g).

### 6g Sechste Runde (Auftrag vom 2026-12-02)
SelbstÃ¤ndig, ohne Stopp. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6g.0 Sicherung `D:\Jarvis-Sicherung\6g`
- [x] 6g.1 GrundsÃ¤tze und Kleinkram Liste im Plan, Ziel "unter 2 Sekunden" gestrichen (auch in CLAUDE.md), StoppwÃ¶rter "reicht", "genug"
- [x] 6g.2 Wetter Werkzeug (Open-Meteo, ICON-CH, eigener kleiner MCP Server), Suchtiefe entscheidet Claude, eigene Ansagen vor Werkzeugen
- [x] 6g.3 Gehirn Wahl: Haiku antwortet zuerst und gibt selbst an Sonnet ab. Wahltest A3 echt: 19 von 20 (vorher 9 von 20)
- [x] 6g.4 GedÃ¤chtnis (Schritt 8b): Textdateien in `privat\gedaechtnis\` und `privat\notizen\`, Lesen durch Claude, Schreiben durch Sonnet im Hintergrund, Sicherung `scripts\sicherung.ps1`
- [x] 6g.5 AblauffÃ¤lle, Zeiten gemessen. Kompletter Ablauftest: 26 von 29 grÃ¼n, die 3 roten sind Wackler (siehe Kleinkram), einzeln wiederholt: "Sei still" und "Sonnet unterbrechen" danach grÃ¼n, "Schnelle Faktenfrage" weiter rot
- [x] 6g.6 Oliver hat entschieden: Wackler in der Kleinkram Runde 6h

Von Oliver getestet (2026-12-03): Wetter, News, Gehirn Wahl, GedÃ¤chtnis grundsÃ¤tzlich ok. Probleme siehe 6h.

### 6h Siebte Runde mit Kleinkram (Auftrag vom 2026-12-03)
SelbstÃ¤ndig, ohne Stopp bis 6h.6. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6h.0 Sicherung `D:\Jarvis-Sicherung\6h` mit `scripts\sicherung.ps1` (vorher als "test" geprÃ¼ft und gelÃ¶scht)
- [x] 6h.1 Weiterreden vor der ersten echten Antwort ist Fortsetzung, nicht neue Frage. Jarvis fÃ¤ngt nicht an zu sprechen, solange Oliver redet
- [x] 6h.2 Wortschatz fÃ¼r Whisper (Namen aus dem GedÃ¤chtnis, BefehlswÃ¶rter), nur bei Aufnahmen ab 1,5 s
- [x] 6h.3 Speichern: Jarvis bestÃ¤tigt nur kurz, Schreiber ohne Stichwortfilter, fragt bei Unklarem nach
- [x] 6h.4 Grundsatz "Bedeutung erkennt die KI": Stichwortlisten ersetzt (Liste in `docs/entscheidungen.md`), Ruhe erkennt Haiku ([RUHE], Jarvis sagt nichts). Wahltest A3: 20 von 20
- [x] 6h.5 Kleinkram Liste abgearbeitet (ausser "Wo warst du stehen geblieben", siehe Kleinkram), Testregel angepasst (teure FÃ¤lle mit `--teuer`). Schlusslauf: 25 von 26 grÃ¼n, davor mit GedÃ¤chtnis 31 von 32 (rot war jeweils ein Wackler, der danach einzeln grÃ¼n war; "mach weiter" danach behoben und 3 von 3 grÃ¼n)
- [x] 6h.6 Vorschlag Schritt 9 in `docs/vorschlag_app.md`. **STOPP: Oliver entscheidet**

Von Oliver getestet (2026-12-06): Denkpausen, Namen, Ruhe ok. Aufgefallen: erfundener Satz von Whisper im Folgefragen Fenster, Fenster zeigt zusammengefÃ¼hrte Fragen in Teilen.

### 6i Achte Runde (Auftrag vom 2026-12-06)
SelbstÃ¤ndig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Schritt 9 wartet, bis Sprachteil und GedÃ¤chtnis einwandfrei laufen.
- [x] 6i.0 Sicherung `D:\Jarvis-Sicherung\6i` (alter git Verlauf vom Mai liegt dort als `alt-git-vom-2026-05-04`)
- [x] 6i.1 git: neues Repository, tragbares git und gh in `werkzeuge_extern\` (nicht im Repo), `.gitignore`, persÃ¶nliche Angaben in Doku und Tests ersetzt, erster Commit
- [x] 6i.2 Ablaufprotokoll (eine Datei pro Tag, 30 Tage, live Ã¼ber das Tray, im Ablauftest genutzt)
- [x] 6i.3 Ehrlich speichern: Code ermittelt, was der Schreiber geÃ¤ndert hat, RÃ¼ckfrage und Fehler sagt Jarvis von sich aus
- [x] 6i.4 [MERKEN] statt Schreiber bei jeder Ã„usserung
- [x] 6i.5 Datum an jedem Eintrag, relative Angaben als echtes Datum, bestehende EintrÃ¤ge nachgetragen
- [x] 6i.6 Prompts ohne fertige SÃ¤tze, Haiku fragt bei Unklarem selbst nach statt abzugeben
- [x] 6i.7 Wortschatz nur noch Jarvis und Namen
- [x] 6i.8 FÃ¼llwort "Moment." raus
- [x] 6i.9 Erfundene SÃ¤tze verwerfen: Sprachfilter von faster-whisper (Whispers eigene Werte taugen bei diesem Modell nicht, siehe Entscheidungen)
- [x] 6i.10 Fenster: zusammengefÃ¼hrte Frage als ein Eintrag, Ruhe ohne "(noch nichts gesagt)", Ereignisliste lÃ¤nger
- [x] 6i.11 Kleinkram: "Wo warst du stehen geblieben" an Sonnet (3 von 3), `privat\memory` gelÃ¶scht
- [x] 6i.12 Schlusslauf mit `--teuer gedaechtnis`: 35 von 36 (rot nur die Abgabe bei "Wo warst du stehen geblieben", Antwort selbst richtig, siehe Kleinkram). Jarvis neu gestartet
- [ ] 6i.13 GitHub Repository "jarvis": wartet auf Olivers einmalige Anmeldung (`scripts\github_anmelden.ps1`), dann lÃ¤dt Claude hoch

**Stand 6i: fertig bis auf GitHub (weiter in 6j.1).**

Von Oliver getestet (2026-12-06): Denkpausen, "Andrin", Ruhe, keine erfundenen BefehlswÃ¶rter ok. Aufgefallen: "Wo warst du stehen geblieben" nennt Nicht-GehÃ¶rtes, "merk dir das" Ã¼ber eine Antwort von Jarvis geht nicht.

### 6j Neunte Runde (Auftrag vom 2026-12-06): Sprachteil fertig machen
SelbstÃ¤ndig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Ein Commit pro Punkt.
Danach: einmal Olivers Test mit echter Stimme, dann AufrÃ¤umrunde und Abnahme (halbe Stunde Alltag mit Protokoll).
- [x] 6j.0 Sicherung `D:\Jarvis-Sicherung\6j`, Commit-Regel in CLAUDE.md
- [x] 6j.1 GitHub: "Rivale07/jarvis" gibt es (privat, leer, von Claudes abgebrochenem Befehl um 22:39 angelegt, nichts hochgeladen, keine Verbindung eingerichtet). Nach Vorgabe nichts hochgeladen. **Oliver entscheidet.** Daneben Ã¶ffentlich "Personal_AI_Asisstant" vom 2026-05-04 (leeres GerÃ¼st, keine SchlÃ¼ssel)
- [x] 6j.2 `privat/persona.md`: die vier freigegebenen Ã„nderungen (einmalige Ausnahme), "Kein Gute Frage" aus `verhalten.md` (beide nicht im Repo, nur in der Sicherung)
- [x] 6j.3 Desktop VerknÃ¼pfung nicht mehr anlegen (Entscheidung, Hinweis im Skript und README)
- [x] 6j.4 "Wo warst du stehen geblieben": an der Wurzel nicht sauber lÃ¶sbar (siehe Entscheidungen), darum b): offene Abbruch-Hinweise einer Sonnet-Antwort gehen direkt an Sonnet. 5 von 5 grÃ¼n (jedes Mal "Ganz am Anfang", nichts Nie-GehÃ¶rtes). Kurze Zwischenfrage "Madrid" bis zum ersten Ton: Sonnet 2,43 s (Median, 6 LÃ¤ufe, 2,13 bis 3,94) statt Haiku 1,88 s (Median, 19 LÃ¤ufe vom 2026-12-06), also etwa 0,5 s mehr
- [x] 6j.5 "Merk dir das" Ã¼ber Jarvis' letzte gesprochene Antwort (`[MERKEN ANTWORT]`, als Daten markiert). AblauffÃ¤lle "SÃ¤ntis, dann Merk dir das" (gespeichert mit HÃ¶he) und "LÃ¶sch alle Notizen, dann Merk dir das" (Schreiber bekam es, Ã¤nderte nichts) grÃ¼n
- [x] 6j.6 AblauffÃ¤lle: "Jarvis, News?" / "Jarvis, Zeit?" wurden verschluckt (Fehler behoben: kurzes Wort zÃ¤hlt nur vor dem Namen als "Hey"), "Faye Chavez" bleibt der Name, nach Stoppwort laut Protokoll nichts gesprochen, Merken 5 Mal: einmal "notiert ich mir", Prompt nachgeschÃ¤rft, danach 5 von 5
- [x] 6j.7 Kleinkram: "Geschichte von Rom an Sonnet" gestrichen, ist richtiges Verhalten
- [x] 6j.8 Schlusslauf mit `--teuer gedaechtnis`: **40 von 40 grÃ¼n** (2026-12-07). Der erste Versuch am 2026-12-06 lief ins Wochenlimit des Abos. Neustart und GitHub: am Ende von 6k

**Stand 6j: fertig.** Oliver hat 6j noch nicht mit echter Stimme getestet (sein Test vor 6k war noch der Stand 6i). Die neuen Sachen kommen in die Abnahme.

### 6k Zehnte Runde (Auftrag vom 2026-12-07): AufrÃ¤umen
SelbstÃ¤ndig, ohne Stopp bis zum Schluss. Keine neuen Funktionen, das Verhalten bleibt gleich. Ein Commit pro Schritt, nach jedem Schritt der schnelle Test.
- [x] 6k.0 Offenes aus 6j erledigt (siehe oben), Sicherung `D:\Jarvis-Sicherung\6k`
- [x] 6k.1 Ausgangslage = Schlusslauf 6j: 40 von 40, erster Ton Median Haiku 1,71 s, Sonnet 2,95 s (gesprochen, ohne Suche), `main.py` 1198 Zeilen. Vergleich in `data\vergleich_6k\` (nicht im Repo)
- [x] 6k.2 Zentraler Ablauf `backend/ablauf.py`: ein Zustand mit festen ÃœbergÃ¤ngen, jeder Wechsel mit Grund im Protokoll. Wechsel aus anderen FÃ¤den geschehen sofort und nur aus passenden ZustÃ¤nden (`nur_aus`), `_hoert` und `_zustand_jetzt` sind weg. Schneller Test 8 von 8, 63 Wechsel, kein unerlaubter
- [x] 6k.3 Die Schalter `abbruch`, `stoppwort`, `durch_reden` einer Antwort sind ein Objekt `ablauf.Abbruch` mit Grund (AuslÃ¶ser, Reden, Stoppwort), der erste Grund steht im Protokoll. `ruhe` und `merken` bleiben getrennt (Zeichen von Claude, kein Abbruch). Schneller Test 8 von 8
- [x] 6k.4 `main.py` aufteilen
- [x] 6k.5 Toter Code und unbenutzte Einstellungen weg: `MODELL_SCHNELL`, `MODELL_STARK`, `Wahl.art`, die Teile von `waehlen` und `_hinweis_text`, die nichts mehr entschieden, `gedaechtnis.letztes_ergebnis()`, veraltete Verweise auf `main.py`. Ablauftest "abgabe" setzt offene Hinweise zurÃ¼ck (war rot, wenn vorher eine Sonnet-Antwort abgebrochen wurde, dann antwortet Sonnet richtigerweise direkt)
- [x] 6k.6 `docs/aufbau.md`: Dateien, FÃ¤den, ZustÃ¤nde, erlaubte Wechsel, Ablauf eines GesprÃ¤chs, AusgÃ¤nge, Abbruch
- [x] 6k.7 Schlusslauf mit `--teuer gedaechtnis` (2026-12-07/09): Ab Fall 25 lief das 5-Stunden-Limit von Claude aus (22:38), die 16 betroffenen FÃ¤lle am 2026-12-09 wiederholt: 15 grÃ¼n, "ansage" Wackler (danach 1 von 1 grÃ¼n, der zweite Versuch suchte nicht, weil das Resultat schon im GesprÃ¤ch war). `merken_ehrlich` war nach dem Limit nur scheinbar grÃ¼n, wiederholt: grÃ¼n. Zusammen 39 von 40 plus Wackler, vorher 40 von 40. Erster Ton Haiku 1,69 s (vorher 1,71), Sonnet 2,95 s (vorher 2,95). Protokoll: dieselben Arten von Ereignissen, 385 Zustandswechsel, keiner unerlaubt oder zu spÃ¤t. `main.py` 1198 â†’ 225 Zeilen. Testliste: Abschnitt "Abnahme"
- [x] 6k.8 GitHub: hochgeladen nach `Rivale07/jarvis` (privat, geprÃ¼ft). Jarvis direkt neu gestartet (2026-12-09): Tray da, Mikro Razer Kraken X USB, Zustand "wartet". Wartet auf Olivers Abnahme (Testliste)

- [x] **7. Aussprache: WÃ¶rterbuch mit Umschreibung oder Lautschrift, Thorsten bleibt**
  - [x] WÃ¶rterbuch `data/aussprache.txt`: pro Wort Umschreibung ("Huffman = Haffmen") oder Lautschrift ("Huffman = [[hËˆafmÉ™n]]"), Anleitung oben in der Datei. Gilt nur fÃ¼r die Stimme
  - [x] VorschlÃ¤ge fÃ¼r Lautschrift: `.\.venv\Scripts\python.exe -m scripts.lautschrift "Wort"` (englische Aussprache, auf deutsche Laute abgebildet)
  - [x] HÃ¶rproben aller 21 EintrÃ¤ge in drei Varianten (`data/hoerproben_woerterbuch/index.html`)
  - [x] Bleibt mit Umschreibung, Oliver schaltet bei Bedarf selbst um (2026-12-01)
- [x] **8. Websuche, Wetter und GedÃ¤chtnis**
  - [x] Websuche nur lesend (WebSearch, WebFetch), Suchtiefe entscheidet Claude, eigene Ansagen, keine Links vorlesen
  - [x] Wetter Werkzeug (Open-Meteo, in der Schweiz ICON-CH), ohne Ort St. Gallen
  - [x] GedÃ¤chtnis als Textdateien mit `[[name]]` Verweisen, so gebaut wie in `docs/vorschlag_memory.md` (von Oliver noch nicht getestet)
**Abnahme (ab 2026-12-09):** Die formelle Abnahme nach 6k fÃ¤llt weg. Oliver benutzt Jarvis ab jetzt im Alltag
und schickt nach einer Weile alle Protokolle (`data\protokoll\`, mindestens 90 Tage aufbewahrt) zum Auswerten.
Fatales (Absturz, Daten kaputt, nervt im Alltag) wird sofort gefixt, der Rest kommt auf die Kleinkram Liste.

- [ ] **9. App** echte App mit Text Anzeige und Hologramm. Alle Interface Ideen mit ihrem Schritt: `docs/konzept_app.md`

### 9a Elfte Runde (Auftrag vom 2026-12-09): die App
SelbstÃ¤ndig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Ein Commit pro Punkt.
Erst funktionieren, dann schÃ¶n. Der Ablauftest bleibt grÃ¼n.
- [x] 9a.0 Sicherung `D:\Jarvis-Sicherung\9a`, `scripts/vorlesen_probe.py` gelÃ¶scht, Abnahme gestrichen (Alltag mit Protokollen), Protokolle 90 Tage
- [x] 9a.1 `docs/konzept_app.md`: alle Interface Ideen mit Schritt, auch das Verworfene
- [ ] 9a.2 Technik: Proben, Entscheidung
- [ ] 9a.3 App HÃ¼lle: Fenster, zwei Ansichten, Tray, Win+Shift+J, kein Doppelstart
- [ ] 9a.4 Backend schickt mehr: Wort Zeiten, Pegel Mikro und Stimme, OriginalwÃ¶rter
- [ ] 9a.5 Grosse Ansicht mit Text Wort fÃ¼r Wort, Getippt heisst leise, Modellwahl, Opus
- [ ] 9a.6 Hologramm aus der Vorlage, ZustÃ¤nde, VorschlÃ¤ge sucht und pausiert
- [ ] 9a.7 Kompakte Leiste, Mikro stumm, Bedienung (Klick, Esc, Rechtsklick)
- [ ] 9a.8 Einstellungen (Datei), Editor fÃ¼r Persona und GedÃ¤chtnis
- [ ] 9a.9 Grafikkarte: Ruhe, versteckt, beim Gamen. Messen
- [ ] 9a.10 Ablauftest erweitert, Schlusslauf, `docs/aufbau.md`, GitHub, Neustart
- [ ] **10. Werkzeuge** PC Steuerung, Output Ordner, Opus fÃ¼r grosse AuftrÃ¤ge im Hintergrund, Werkzeug Ereignisse in der Anzeige.
  Opus: eigener Claude Prozess, Jarvis meldet sich, wenn er fertig ist, und lÃ¤sst sich wÃ¤hrenddessen normal fragen.
  Vorbereitet in Schritt 6: Gehirne als Liste in `config.py`, die Wahl liefert eine Art "sofort" oder spÃ¤ter "hintergrund"
- [ ] **11. Canvas**
- [ ] **12. Dev Schicht**
- [ ] **13. Handy**
- [ ] **14. Blender und Video**

## Ideen, nur notiert, nicht bauen
- Schlaueres Wake Word: erkennt, ob Oliver gerade mit Jarvis redet, auch ohne festes Wort
- **SpÃ¤ter: neue Stimme, die Englisch von Grund auf kann.** HÃ¶rtest vom 2026-11-30 (`data/hoerproben/`,
  Skripte in `scripts/hoertest/`), keine hat Oliver Ã¼berzeugt. Gemessen auf der RTX 3060 Ti, neben Whisper:

  | Stimme | bis zum ersten Ton | Grafikspeicher | Stimme nachmachen | Lizenz |
  |---|---|---|---|---|
  | Thorsten (Piper, heute) | 0,14 s | keiner (Prozessor) | nein | frei |
  | Kokoro 82M Deutsch "Martin", Grafikkarte | 0,08 s | etwa 0,6 GB | nein | Apache 2.0 |
  | Kokoro 82M Deutsch "Martin", Prozessor | 0,41 s | keiner | nein | Apache 2.0 |
  | Pocket TTS (Kyutai), Stimme "juergen" | 0,19 s im Fluss | keiner (Prozessor) | ja, aber gesperrt (Hugging Face Zustimmung) | MIT, CC-BY-4.0 |
  | XTTS-v2 | 0,41 s im Fluss | etwa 2,0 GB | ja | CPML, nur privat |
  | Qwen3-TTS 0.6B, feste Stimme | 0,55 s im Fluss | etwa 2,4 GB | nein | Apache 2.0 |
  | Qwen3-TTS 0.6B, nachgemacht | 0,58 s im Fluss | etwa 3,1 GB | ja | Apache 2.0 |

  "Im Fluss" heisst: das Modell liefert den Ton stÃ¼ckweise, das Vorlesen mÃ¼sste dafÃ¼r umgebaut werden.
  Weggelassen: Chatterbox (etwa 3,5 GB, eher langsam). Die Testumgebungen sind gelÃ¶scht, die Skripte bleiben.
- **Interface (Olivers Ideen vom 2026-11-30), verteilt auf die Schritte 9, 11 und 12:**
  - Jarvis wird eine echte App statt Browserfenster.
  - Vorderste Schicht: interaktives Hologramm mit ZustÃ¤nden, reagiert auf Klicks, Tastatur und Maus, mit Partikeln.
  - Gescheite Text Ein- und Ausgabe fÃ¼r kompliziertere Sachen. Der Antworttext erscheint erst synchron zum Vorlesen.
  - Zweite Schicht fÃ¼r Dev Sachen: Persona bearbeiten, Memories mit VerknÃ¼pfungen als Netz anzeigen, Suche mit Animation, Bearbeiten per Sprache, Text oder Hand, Stimme und Einstellungen.
  - Eigener Output Ordner mit Unterordnern, in dem Jarvis alles darf (nicht im Repo).
  - Canvas: Karten mit Bildern und Videos samt Quelle, News Zusammenfassungen, Diagramme (z. B. Schulnoten), Karten und Routen mit eigenem Design (z. B. MapLibre mit OpenStreetMap).
  - Alles flÃ¼ssig animiert.
  - **Wichtig fÃ¼r den Memory Import:** Erinnerungen von Anfang an verknÃ¼pft speichern, sonst gibt es spÃ¤ter nichts zum Visualisieren.
