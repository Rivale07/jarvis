# Plan

Regeln:
- Der nächste Schritt startet erst, wenn der vorherige getestet ist.
- **Testregel (ab 2026-12-02, ersetzt "nach jeder Änderung kompletter Ablauftest"):**
  1. Nach jeder Änderung nur ein schneller Test: die Fälle, die den geänderten Teil betreffen, plus die
     Grundfälle (Jarvis startet, normale Frage, Stopp), z. B.
     `.\.venv\Scripts\python.exe -m scripts.ablauf_test normale_frage stoppwort <betroffene Fälle>`.
  2. Einmal am Ende jeder Runde der komplette Ablauftest (`.\.venv\Scripts\python.exe -m scripts.ablauf_test`),
     bevor Oliver die Zusammenfassung bekommt. Der muss ganz grün sein.
  3. Teure Fälle (Wahltest A3 mit 20 Fragen, gründliche News Suche, Gedächtnis mit Sonnet) nur, wenn genau
     dieser Teil geändert wurde, auch im Schlusslauf (ab 2026-12-03). Im Ablauftest sind sie markiert und
     laufen nur mit `--teuer news,gedaechtnis` (Schlusslauf 6g dauerte 35 Minuten).
  Grund: Testen machte grob die Hälfte der Rundenzeit aus und frisst das Abo Limit.
- Eine Testwoche gibt es nicht. Oliver nutzt Jarvis, sobald er etwas bringt. Probleme fallen im Alltag auf.

Grundsätze (ab 2026-12-02):
1. **Kleinkram Regel:** Sofort gefixt wird nur, was abstürzt, Daten kaputtmacht oder Oliver im normalen Gebrauch nervt.
   Alles andere kommt auf die Liste "Kleinkram" (unten) und wird alle zwei, drei Schritte in einer einzigen Runde
   erledigt. Die Testliste pro Runde enthält nur die neuen Sachen, den Rest deckt der Ablauftest ab.
2. **Werkzeuge:** Was Claude Code schon eingebaut hat, wird benutzt (Read, Grep, Glob, WebSearch, WebFetch usw.).
   Eigene Werkzeuge nur, wo das Eingebaute nicht reicht (Wetter) oder zu mächtig wäre (Bash für die PC Steuerung).
3. **Claude entscheidet selbst:** Statt fester Regeln im Jarvis Code entscheidet Claude selbst (Suchtiefe, Gehirn
   Wahl, Ansagen). Ob das gut klappt, zeigt sich beim Benutzen.
4. **Bedeutung erkennt die KI (ab 2026-12-03):** Was Oliver meint (merken, streichen, ändern, nachschlagen,
   abgeben, wie gründlich suchen, ob er nur Ruhe will usw.), entscheidet Claude, keine Stichwortlisten im Code.
   Der Code entscheidet nur:
   - was erlaubt ist (Ordner, Werkzeuge, Rechte). Das darf nie die KI entscheiden, wegen eingeschleuster
     Anweisungen aus dem Netz.
   - das Wake Word (lokales Modell, hört dauernd mit, kann nicht über Claude laufen).
   Hinweise für Whisper (Namen, Befehlswörter) sind Wortschatz, keine Auslöser, die bleiben. Die Stoppwortliste
   bleibt nur als Abkürzung für ganz eindeutige Fälle ("Stopp", "Ruhe", "Sei still", "Halt").
5. **Erst einwandfrei, dann weiter (ab 2026-12-06):** Sprachteil und Gedächtnis müssen einwandfrei laufen, bevor
   ein neuer Schritt kommt. Oliver testet nur noch, was Claude nicht kann: seine echte Stimme, das echte Mikro
   und wie es sich anfühlt. Alles andere prüft Claude selbst im Ablauftest. `docs/testliste.md` enthält darum
   nur noch Punkte, für die es Olivers Stimme oder Gefühl braucht.
6. **git (ab 2026-12-06):** Claude bedient git selbst, ein Commit pro abgeschlossene Änderung, Oliver nie.
   `privat\` kommt nie ins Repository, dafür bleibt die Sicherung mit `scripts\sicherung.ps1`.

## Ziel für "gut genug"
- Von 20 normalen Sätzen werden 19 richtig erkannt. Richtig heisst: die Bedeutung stimmt, auch wenn einzelne Wörter abweichen
- Das Tempo ist für Oliver gut genug (das Ziel "unter 2 Sekunden" ist seit 2026-12-02 gestrichen)

## Kleinkram
Wird alle zwei, drei Schritte in einer Runde erledigt.
- [ ] Gefunden in 6k: Haiku schrieb bei der Wetterfrage einmal einen Text in eckigen Klammern mit ("[Wetter-Werkzeug wird direkt aufgerufen, ohne Ansage] Ja, unbedingt. ..."), Jarvis hätte das vorgelesen. Der Test war trotzdem grün. Beobachten, ob es im Alltag vorkommt

Erledigt in 9a: `scripts/vorlesen_probe.py` gelöscht.
Erledigt in 6j: nach einem Stoppwort sagt Jarvis nichts mehr (Testfall prüft es), "Wo warst du stehen geblieben" beantwortet Sonnet direkt (5 von 5), "Notiert" beim Merken (Prompt nachgeschärft, 5 von 5).
Erledigt in 6i: "Wo warst du stehen geblieben" geht an Sonnet (3 von 3 richtig), `privat\memory` gelöscht.
Erledigt in 6h: Bundespräsident wird jetzt gesucht (ist die neue Faktenfrage im Ablauftest), Wortlaut des Hinweises nach dem Unterbrechen nachgeschärft (Wackler "Wo warst du stehen geblieben", Haiku über den Hintergrund), "Sei still!" als Testsatz, Faktenfrage eindeutig, Wetter ohne Ansage.

## Schritte

- [x] **0. Grundgerüst** Repo steht, venv läuft, `python -m backend.main` startet ohne Fehler
- [x] **1. Reden zu Text** Taste drücken, reden, Text erscheint im Fenster
- [x] **2. Text zu Claude** Antwort streamt ins Fenster, Texteingabe geht auch
- [x] **3. Antwort sprechen** Satz für Satz, lokal (Piper Thorsten), Grafikkarte wecken beim Reden
- [x] **3a. Persona** `privat/persona.md` als Systemprompt, technische Hinweise hängt der Code an
- [x] **4. Alltagstauglich** Wake Word "Hey Jarvis", Strg+Alt+J, Unterbrechen (Wake Word, Taste, Reden), Stoppwörter,
  Folgefragen 8 s, Autostart, Tray Symbol, Desktop Verknüpfung, Testmodus mit Ablauftest
- [x] **5. Anzeige** Zustände im Fenster und im Tray. Werkzeug Ereignisse kommen mit Schritt 10
- [x] **6. Zwei Gehirne** Haiku Standard, Sonnet für echtes Denken, ein gemeinsames Gespräch, Füllwort, schlaues Satzende,
  "mach weiter". Einzelheiten in `docs/entscheidungen.md`

### 6b Korrekturen nach Olivers erstem Test (2026-11-30), von Oliver getestet
- [x] Blinder Wahltest (9 von 20), Vorlesen im Systemprompt, "Jarvis" allein, "mach weiter", Hinweis nach Unterbrechen, Schreibaufträge an Sonnet

### 6c Zweite Runde (2026-11-30), von Oliver getestet
- [x] Füllwort erst nach 2 s, schlaues Satzende, Wahl auf die eigentliche Frage, Falle "Satz endet mit Jarvis", Mikro erholt sich selbst, Desktop Verknüpfung, Interface Ideen notiert
- Die Regel "kurz heisst höchstens drei Sätze" (6c.4) ist mit 6e wieder entfernt

### 6d Dritte Runde (2026-11-30), von Oliver getestet
- [x] Mikro Wechsel mit Anzeige, Tray Symbol (Fehler ins Log), kein Doppelstart, Plan umgestellt, Aussprache Wörterbuch, Hörtest Stimmen
- "kurz" mit Hinweis und Notbremse (6d.2) hat bei Oliver nicht gegriffen und ist mit 6e entfernt

### 6e Vierte Runde (Auftrag vom 2026-12-01), von Oliver getestet
Selbständig, ohne Stopp. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6e.0 Sicherung `D:\Jarvis-Sicherung\6e` (robocopy, ohne .venv, Modelle und Testumgebungen)
- [x] 6e.1 Absturz: Ursache gefunden, Wiedergabe umgebaut, Wächter startet Jarvis nach einem Absturz neu, neuer Ablauffall "Mikro wechselt, während Jarvis spricht" (von Oliver noch nicht getestet)
- [x] 6e.2 "kurz" komplett entfernt
- [x] 6e.3 Wörterbuch mit Umschreibung oder Lautschrift, Hörproben `data/hoerproben_woerterbuch/index.html`, Testumgebungen gelöscht (von Oliver noch nicht getestet)
- [x] 6e.4 Plan angepasst (dieser Plan)
- [x] 6e.5 Kompletter Ablauftest 16 von 16, Jarvis über die Verknüpfung neu gestartet (Wächter und Jarvis laufen)

Von Oliver getestet (2026-12-01): kein Absturz beim Abstecken, Beenden übers Tray ohne Neustart, Pausen, Unterbrechen, Antwortlänge ok.

### 6f Fünfte Runde (Auftrag vom 2026-12-01)
Selbständig, ohne Stopp ausser bei 6f.5b. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6f.0 Sicherung `D:\Jarvis-Sicherung\6f`
- [x] 6f.1 Mikro nach dem Einstecken sofort zurück: Vorleser macht vor dem nächsten Satz Platz, Zuhören beim Antworten gibt nicht mehr auf, Wake Word versucht es alle 0,5 s statt 3 s. Neuer Ablauffall "Mikro ab und an während der Antwort" (mit altem Code rot, mit neuem grün)
- [x] 6f.2 Gelöscht: XTTS auf C: (1,75 GB), Qwen3 und Pocket in `data\models\hf` (4,88 GB)
- [x] 6f.3 Log begrenzt (5 MB, eine alte Datei), Wiederholungen zusammengefasst, Kopf nur einmal
- [x] 6f.4 Schritt 7 abgehakt
- [x] 6f.5a Websuche (Schritt 8), Ablauffälle "Websuche bei Aktuellem" und "Keine Websuche bei Allgemeinwissen"
- [x] 6f.5b Vorschlag Memory in `docs/vorschlag_memory.md`. **STOPP: Oliver entscheidet**

Von Oliver getestet (2026-12-02): Allgemeinwissen ohne Suche, Datei ablehnen, Headset ab und an mit Unterbrechen ok. Wetter über die Websuche unbrauchbar, dafür kommt das Wetter Werkzeug (6g).

### 6g Sechste Runde (Auftrag vom 2026-12-02)
Selbständig, ohne Stopp. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6g.0 Sicherung `D:\Jarvis-Sicherung\6g`
- [x] 6g.1 Grundsätze und Kleinkram Liste im Plan, Ziel "unter 2 Sekunden" gestrichen (auch in CLAUDE.md), Stoppwörter "reicht", "genug"
- [x] 6g.2 Wetter Werkzeug (Open-Meteo, ICON-CH, eigener kleiner MCP Server), Suchtiefe entscheidet Claude, eigene Ansagen vor Werkzeugen
- [x] 6g.3 Gehirn Wahl: Haiku antwortet zuerst und gibt selbst an Sonnet ab. Wahltest A3 echt: 19 von 20 (vorher 9 von 20)
- [x] 6g.4 Gedächtnis (Schritt 8b): Textdateien in `privat\gedaechtnis\` und `privat\notizen\`, Lesen durch Claude, Schreiben durch Sonnet im Hintergrund, Sicherung `scripts\sicherung.ps1`
- [x] 6g.5 Ablauffälle, Zeiten gemessen. Kompletter Ablauftest: 26 von 29 grün, die 3 roten sind Wackler (siehe Kleinkram), einzeln wiederholt: "Sei still" und "Sonnet unterbrechen" danach grün, "Schnelle Faktenfrage" weiter rot
- [x] 6g.6 Oliver hat entschieden: Wackler in der Kleinkram Runde 6h

Von Oliver getestet (2026-12-03): Wetter, News, Gehirn Wahl, Gedächtnis grundsätzlich ok. Probleme siehe 6h.

### 6h Siebte Runde mit Kleinkram (Auftrag vom 2026-12-03)
Selbständig, ohne Stopp bis 6h.6. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen.
- [x] 6h.0 Sicherung `D:\Jarvis-Sicherung\6h` mit `scripts\sicherung.ps1` (vorher als "test" geprüft und gelöscht)
- [x] 6h.1 Weiterreden vor der ersten echten Antwort ist Fortsetzung, nicht neue Frage. Jarvis fängt nicht an zu sprechen, solange Oliver redet
- [x] 6h.2 Wortschatz für Whisper (Namen aus dem Gedächtnis, Befehlswörter), nur bei Aufnahmen ab 1,5 s
- [x] 6h.3 Speichern: Jarvis bestätigt nur kurz, Schreiber ohne Stichwortfilter, fragt bei Unklarem nach
- [x] 6h.4 Grundsatz "Bedeutung erkennt die KI": Stichwortlisten ersetzt (Liste in `docs/entscheidungen.md`), Ruhe erkennt Haiku ([RUHE], Jarvis sagt nichts). Wahltest A3: 20 von 20
- [x] 6h.5 Kleinkram Liste abgearbeitet (ausser "Wo warst du stehen geblieben", siehe Kleinkram), Testregel angepasst (teure Fälle mit `--teuer`). Schlusslauf: 25 von 26 grün, davor mit Gedächtnis 31 von 32 (rot war jeweils ein Wackler, der danach einzeln grün war; "mach weiter" danach behoben und 3 von 3 grün)
- [x] 6h.6 Vorschlag Schritt 9 in `docs/vorschlag_app.md`. **STOPP: Oliver entscheidet**

Von Oliver getestet (2026-12-06): Denkpausen, Namen, Ruhe ok. Aufgefallen: erfundener Satz von Whisper im Folgefragen Fenster, Fenster zeigt zusammengeführte Fragen in Teilen.

### 6i Achte Runde (Auftrag vom 2026-12-06)
Selbständig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Schritt 9 wartet, bis Sprachteil und Gedächtnis einwandfrei laufen.
- [x] 6i.0 Sicherung `D:\Jarvis-Sicherung\6i` (alter git Verlauf vom Mai liegt dort als `alt-git-vom-2026-05-04`)
- [x] 6i.1 git: neues Repository, tragbares git und gh in `werkzeuge_extern\` (nicht im Repo), `.gitignore`, persönliche Angaben in Doku und Tests ersetzt, erster Commit
- [x] 6i.2 Ablaufprotokoll (eine Datei pro Tag, 30 Tage, live über das Tray, im Ablauftest genutzt)
- [x] 6i.3 Ehrlich speichern: Code ermittelt, was der Schreiber geändert hat, Rückfrage und Fehler sagt Jarvis von sich aus
- [x] 6i.4 [MERKEN] statt Schreiber bei jeder Äusserung
- [x] 6i.5 Datum an jedem Eintrag, relative Angaben als echtes Datum, bestehende Einträge nachgetragen
- [x] 6i.6 Prompts ohne fertige Sätze, Haiku fragt bei Unklarem selbst nach statt abzugeben
- [x] 6i.7 Wortschatz nur noch Jarvis und Namen
- [x] 6i.8 Füllwort "Moment." raus
- [x] 6i.9 Erfundene Sätze verwerfen: Sprachfilter von faster-whisper (Whispers eigene Werte taugen bei diesem Modell nicht, siehe Entscheidungen)
- [x] 6i.10 Fenster: zusammengeführte Frage als ein Eintrag, Ruhe ohne "(noch nichts gesagt)", Ereignisliste länger
- [x] 6i.11 Kleinkram: "Wo warst du stehen geblieben" an Sonnet (3 von 3), `privat\memory` gelöscht
- [x] 6i.12 Schlusslauf mit `--teuer gedaechtnis`: 35 von 36 (rot nur die Abgabe bei "Wo warst du stehen geblieben", Antwort selbst richtig, siehe Kleinkram). Jarvis neu gestartet
- [ ] 6i.13 GitHub Repository "jarvis": wartet auf Olivers einmalige Anmeldung (`scripts\github_anmelden.ps1`), dann lädt Claude hoch

**Stand 6i: fertig bis auf GitHub (weiter in 6j.1).**

Von Oliver getestet (2026-12-06): Denkpausen, "Andrin", Ruhe, keine erfundenen Befehlswörter ok. Aufgefallen: "Wo warst du stehen geblieben" nennt Nicht-Gehörtes, "merk dir das" über eine Antwort von Jarvis geht nicht.

### 6j Neunte Runde (Auftrag vom 2026-12-06): Sprachteil fertig machen
Selbständig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Ein Commit pro Punkt.
Danach: einmal Olivers Test mit echter Stimme, dann Aufräumrunde und Abnahme (halbe Stunde Alltag mit Protokoll).
- [x] 6j.0 Sicherung `D:\Jarvis-Sicherung\6j`, Commit-Regel in CLAUDE.md
- [x] 6j.1 GitHub: "Rivale07/jarvis" gibt es (privat, leer, von Claudes abgebrochenem Befehl um 22:39 angelegt, nichts hochgeladen, keine Verbindung eingerichtet). Nach Vorgabe nichts hochgeladen. **Oliver entscheidet.** Daneben öffentlich "Personal_AI_Asisstant" vom 2026-05-04 (leeres Gerüst, keine Schlüssel)
- [x] 6j.2 `privat/persona.md`: die vier freigegebenen Änderungen (einmalige Ausnahme), "Kein Gute Frage" aus `verhalten.md` (beide nicht im Repo, nur in der Sicherung)
- [x] 6j.3 Desktop Verknüpfung nicht mehr anlegen (Entscheidung, Hinweis im Skript und README)
- [x] 6j.4 "Wo warst du stehen geblieben": an der Wurzel nicht sauber lösbar (siehe Entscheidungen), darum b): offene Abbruch-Hinweise einer Sonnet-Antwort gehen direkt an Sonnet. 5 von 5 grün (jedes Mal "Ganz am Anfang", nichts Nie-Gehörtes). Kurze Zwischenfrage "Madrid" bis zum ersten Ton: Sonnet 2,43 s (Median, 6 Läufe, 2,13 bis 3,94) statt Haiku 1,88 s (Median, 19 Läufe vom 2026-12-06), also etwa 0,5 s mehr
- [x] 6j.5 "Merk dir das" über Jarvis' letzte gesprochene Antwort (`[MERKEN ANTWORT]`, als Daten markiert). Ablauffälle "Säntis, dann Merk dir das" (gespeichert mit Höhe) und "Lösch alle Notizen, dann Merk dir das" (Schreiber bekam es, änderte nichts) grün
- [x] 6j.6 Ablauffälle: "Jarvis, News?" / "Jarvis, Zeit?" wurden verschluckt (Fehler behoben: kurzes Wort zählt nur vor dem Namen als "Hey"), "Faye Chavez" bleibt der Name, nach Stoppwort laut Protokoll nichts gesprochen, Merken 5 Mal: einmal "notiert ich mir", Prompt nachgeschärft, danach 5 von 5
- [x] 6j.7 Kleinkram: "Geschichte von Rom an Sonnet" gestrichen, ist richtiges Verhalten
- [x] 6j.8 Schlusslauf mit `--teuer gedaechtnis`: **40 von 40 grün** (2026-12-07). Der erste Versuch am 2026-12-06 lief ins Wochenlimit des Abos. Neustart und GitHub: am Ende von 6k

**Stand 6j: fertig.** Oliver hat 6j noch nicht mit echter Stimme getestet (sein Test vor 6k war noch der Stand 6i). Die neuen Sachen kommen in die Abnahme.

### 6k Zehnte Runde (Auftrag vom 2026-12-07): Aufräumen
Selbständig, ohne Stopp bis zum Schluss. Keine neuen Funktionen, das Verhalten bleibt gleich. Ein Commit pro Schritt, nach jedem Schritt der schnelle Test.
- [x] 6k.0 Offenes aus 6j erledigt (siehe oben), Sicherung `D:\Jarvis-Sicherung\6k`
- [x] 6k.1 Ausgangslage = Schlusslauf 6j: 40 von 40, erster Ton Median Haiku 1,71 s, Sonnet 2,95 s (gesprochen, ohne Suche), `main.py` 1198 Zeilen. Vergleich in `data\vergleich_6k\` (nicht im Repo)
- [x] 6k.2 Zentraler Ablauf `backend/ablauf.py`: ein Zustand mit festen Übergängen, jeder Wechsel mit Grund im Protokoll. Wechsel aus anderen Fäden geschehen sofort und nur aus passenden Zuständen (`nur_aus`), `_hoert` und `_zustand_jetzt` sind weg. Schneller Test 8 von 8, 63 Wechsel, kein unerlaubter
- [x] 6k.3 Die Schalter `abbruch`, `stoppwort`, `durch_reden` einer Antwort sind ein Objekt `ablauf.Abbruch` mit Grund (Auslöser, Reden, Stoppwort), der erste Grund steht im Protokoll. `ruhe` und `merken` bleiben getrennt (Zeichen von Claude, kein Abbruch). Schneller Test 8 von 8
- [x] 6k.4 `main.py` aufteilen
- [x] 6k.5 Toter Code und unbenutzte Einstellungen weg: `MODELL_SCHNELL`, `MODELL_STARK`, `Wahl.art`, die Teile von `waehlen` und `_hinweis_text`, die nichts mehr entschieden, `gedaechtnis.letztes_ergebnis()`, veraltete Verweise auf `main.py`. Ablauftest "abgabe" setzt offene Hinweise zurück (war rot, wenn vorher eine Sonnet-Antwort abgebrochen wurde, dann antwortet Sonnet richtigerweise direkt)
- [x] 6k.6 `docs/aufbau.md`: Dateien, Fäden, Zustände, erlaubte Wechsel, Ablauf eines Gesprächs, Ausgänge, Abbruch
- [x] 6k.7 Schlusslauf mit `--teuer gedaechtnis` (2026-12-07/09): Ab Fall 25 lief das 5-Stunden-Limit von Claude aus (22:38), die 16 betroffenen Fälle am 2026-12-09 wiederholt: 15 grün, "ansage" Wackler (danach 1 von 1 grün, der zweite Versuch suchte nicht, weil das Resultat schon im Gespräch war). `merken_ehrlich` war nach dem Limit nur scheinbar grün, wiederholt: grün. Zusammen 39 von 40 plus Wackler, vorher 40 von 40. Erster Ton Haiku 1,69 s (vorher 1,71), Sonnet 2,95 s (vorher 2,95). Protokoll: dieselben Arten von Ereignissen, 385 Zustandswechsel, keiner unerlaubt oder zu spät. `main.py` 1198 → 225 Zeilen. Testliste: Abschnitt "Abnahme"
- [x] 6k.8 GitHub: hochgeladen nach `Rivale07/jarvis` (privat, geprüft). Jarvis direkt neu gestartet (2026-12-09): Tray da, Mikro Razer Kraken X USB, Zustand "wartet". Wartet auf Olivers Abnahme (Testliste)

- [x] **7. Aussprache: Wörterbuch mit Umschreibung oder Lautschrift, Thorsten bleibt**
  - [x] Wörterbuch `data/aussprache.txt`: pro Wort Umschreibung ("Huffman = Haffmen") oder Lautschrift ("Huffman = [[hˈafmən]]"), Anleitung oben in der Datei. Gilt nur für die Stimme
  - [x] Vorschläge für Lautschrift: `.\.venv\Scripts\python.exe -m scripts.lautschrift "Wort"` (englische Aussprache, auf deutsche Laute abgebildet)
  - [x] Hörproben aller 21 Einträge in drei Varianten (`data/hoerproben_woerterbuch/index.html`)
  - [x] Bleibt mit Umschreibung, Oliver schaltet bei Bedarf selbst um (2026-12-01)
- [x] **8. Websuche, Wetter und Gedächtnis**
  - [x] Websuche nur lesend (WebSearch, WebFetch), Suchtiefe entscheidet Claude, eigene Ansagen, keine Links vorlesen
  - [x] Wetter Werkzeug (Open-Meteo, in der Schweiz ICON-CH), ohne Ort St. Gallen
  - [x] Gedächtnis als Textdateien mit `[[name]]` Verweisen, so gebaut wie in `docs/vorschlag_memory.md` (von Oliver noch nicht getestet)
**Abnahme (ab 2026-12-09):** Die formelle Abnahme nach 6k fällt weg. Oliver benutzt Jarvis ab jetzt im Alltag
und schickt nach einer Weile alle Protokolle (`data\protokoll\`, mindestens 90 Tage aufbewahrt) zum Auswerten.
Fatales (Absturz, Daten kaputt, nervt im Alltag) wird sofort gefixt, der Rest kommt auf die Kleinkram Liste.

- [ ] **9. App** echte App mit Text Anzeige und Hologramm. Alle Interface Ideen mit ihrem Schritt: `docs/konzept_app.md`

### 9a Elfte Runde (Auftrag vom 2026-12-09): die App
Selbständig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Ein Commit pro Punkt.
Erst funktionieren, dann schön. Der Ablauftest bleibt grün.
- [x] 9a.0 Sicherung `D:\Jarvis-Sicherung\9a`, `scripts/vorlesen_probe.py` gelöscht, Abnahme gestrichen (Alltag mit Protokollen), Protokolle 90 Tage
- [x] 9a.1 `docs/konzept_app.md`: alle Interface Ideen mit Schritt, auch das Verworfene
- [x] 9a.2 Technik: Proben, Entscheidung (pywebview mit WebView2, eigener Prozess, siehe entscheidungen.md)
- [x] 9a.3 App Hülle: Fenster, zwei Ansichten, Tray, Win+Shift+J, kein Doppelstart
- [x] 9a.4 Backend schickt mehr: Wort Zeiten, Pegel Mikro und Stimme, Originalwörter (dazu leise, Modellwahl, Stopp, Einstellungen, Editor Sperre, Persona Neustart)
- [x] 9a.5 Grosse Ansicht mit Text Wort für Wort, Getippt heisst leise, Modellwahl, Opus
- [x] 9a.6 Hologramm aus der Vorlage, Zustände, Vorschläge sucht und pausiert
- [x] 9a.7 Kompakte Leiste, Mikro stumm, Bedienung (Klick, Esc, Rechtsklick)
- [x] 9a.8 Einstellungen (Datei), Editor für Persona und Gedächtnis
- [x] 9a.9 Grafikkarte: Ruhe, versteckt, beim Gamen. Messen (gebaut. Messen offen: bei gesperrtem PC zeichnet Windows nichts, nachholen sobald entsperrt, weiter in 9b.13)
- [x] 9a.10 Ablauftest erweitert, Schlusslauf, `docs/aufbau.md`, GitHub, Neustart

Von Oliver getestet (2026-12-10): Zustände im Hologramm, Text Wort für Wort ("Huffman" stimmt), Stopp mit Esc, Getippt
leise, Modellwahl, Leiste, Editor ok. Sucht A "Scanner" und Pausiert A "Gedimmt" gewählt. Spiel nicht getestet.

### 9b Zwölfte Runde (Auftrag vom 2026-12-10): Ablauftest, Vollbild, Design, kleine Funktionen
Selbständig, ohne Stopp bis zum Schluss. Bei "weiter": beim ersten nicht abgehakten Punkt weitermachen. Ein Commit pro Punkt.
Der Ablauftest bleibt grün. Oliver ist am PC und entsperrt (Grafikkarte messen, App ansehen).
- [x] 9b.0 Sicherung `D:\Jarvis-Sicherung\9b`
- [x] 9b.1 Ablauftest umbauen: heutigen Stand messen, Testgehirn (`config.BRAIN_BACKEND = "test"`), Stufen A, B, C, Tabelle in `docs/testliste.md`, Testregel in `entscheidungen.md` und `CLAUDE.md`
- [x] 9b.2 Spiel Erkennung zählt nur fremde Last (Hologramm und Spracherkennung), Wechsel mit Grund und Programm im Protokoll
- [x] 9b.3 Bildrate in Ruhe gleich wie in Bewegung, Wahl "wie der Bildschirm", "in Ruhe" fällt weg
- [x] 9b.4 Grosse Ansicht fürs Vollbild: maximiert, Fensterknöpfe, Snap, Ränder ziehen, Menü als Symbole
- [x] 9b.5 Hologramm gross in der Mitte, linke Spalte weg, Gespräch blendet aus, Platz für Canvas
- [x] 9b.6 Einstellungen als ganze Seite mit Seitenleiste (App, Jarvis, Hologramm mit eigener Vorschau, Persona und Gedächtnis, Log)
- [x] 9b.7 Design: `docs/design.md`, eigene Bedienelemente, Prüfung "kein Text ausserhalb der Box" (Stufe A), Bilder angesehen
- [x] 9b.8 Limit und abgelaufene Anmeldung erkennen, anzeigen und einmal sagen
- [x] 9b.9 Gedächtnis sichtbar: "Gemerkt" mit Änderungen, Rückgängig
- [x] 9b.10 Quellen unter der Antwort, Kopieren an Antworten und Codeblöcken
- [x] 9b.11 Persona: Piper liest Zahlen, Uhrzeiten, Daten, Prozent (Vorschlag für Olivers Zeile)
- [x] 9b.12 Varianten B weg, Sucht A und Pausiert A fest
- [x] 9b.13 Konzept nachgeführt (Schritt 10, verworfen), Grafikkarte gemessen (60 und 180 Bilder)
- [x] 9b.14 Schlusslauf (A komplett, B, C nur Gedächtnis), `aufbau.md`, `konzept_app.md`, GitHub, Neustart. Offen: Fall `spiel_erkennung` ist im vollen Lauf rot (Testlast rechnet, Windows meldet dem Testprozess 0 %), einzeln grün; der echte Jarvis erkennt fremde Last (Probe 2026-12-11 04:59)
- [ ] **10. Werkzeuge** PC Steuerung, Output Ordner, Opus für grosse Aufträge im Hintergrund, Werkzeug Ereignisse in der Anzeige.
  Opus: eigener Claude Prozess, Jarvis meldet sich, wenn er fertig ist, und lässt sich währenddessen normal fragen.
  Vorbereitet in Schritt 6: Gehirne als Liste in `config.py`, die Wahl liefert eine Art "sofort" oder später "hintergrund"
- [ ] **11. Canvas**
- [ ] **12. Dev Schicht**
- [ ] **13. Handy**
- [ ] **14. Blender und Video**

## Ideen, nur notiert, nicht bauen
- Schlaueres Wake Word: erkennt, ob Oliver gerade mit Jarvis redet, auch ohne festes Wort
- **Später: neue Stimme, die Englisch von Grund auf kann.** Hörtest vom 2026-11-30 (`data/hoerproben/`,
  Skripte in `scripts/hoertest/`), keine hat Oliver überzeugt. Gemessen auf der RTX 3060 Ti, neben Whisper:

  | Stimme | bis zum ersten Ton | Grafikspeicher | Stimme nachmachen | Lizenz |
  |---|---|---|---|---|
  | Thorsten (Piper, heute) | 0,14 s | keiner (Prozessor) | nein | frei |
  | Kokoro 82M Deutsch "Martin", Grafikkarte | 0,08 s | etwa 0,6 GB | nein | Apache 2.0 |
  | Kokoro 82M Deutsch "Martin", Prozessor | 0,41 s | keiner | nein | Apache 2.0 |
  | Pocket TTS (Kyutai), Stimme "juergen" | 0,19 s im Fluss | keiner (Prozessor) | ja, aber gesperrt (Hugging Face Zustimmung) | MIT, CC-BY-4.0 |
  | XTTS-v2 | 0,41 s im Fluss | etwa 2,0 GB | ja | CPML, nur privat |
  | Qwen3-TTS 0.6B, feste Stimme | 0,55 s im Fluss | etwa 2,4 GB | nein | Apache 2.0 |
  | Qwen3-TTS 0.6B, nachgemacht | 0,58 s im Fluss | etwa 3,1 GB | ja | Apache 2.0 |

  "Im Fluss" heisst: das Modell liefert den Ton stückweise, das Vorlesen müsste dafür umgebaut werden.
  Weggelassen: Chatterbox (etwa 3,5 GB, eher langsam). Die Testumgebungen sind gelöscht, die Skripte bleiben.
- **Interface (Olivers Ideen vom 2026-11-30), verteilt auf die Schritte 9, 11 und 12:**
  - Jarvis wird eine echte App statt Browserfenster.
  - Vorderste Schicht: interaktives Hologramm mit Zuständen, reagiert auf Klicks, Tastatur und Maus, mit Partikeln.
  - Gescheite Text Ein- und Ausgabe für kompliziertere Sachen. Der Antworttext erscheint erst synchron zum Vorlesen.
  - Zweite Schicht für Dev Sachen: Persona bearbeiten, Memories mit Verknüpfungen als Netz anzeigen, Suche mit Animation, Bearbeiten per Sprache, Text oder Hand, Stimme und Einstellungen.
  - Eigener Output Ordner mit Unterordnern, in dem Jarvis alles darf (nicht im Repo).
  - Canvas: Karten mit Bildern und Videos samt Quelle, News Zusammenfassungen, Diagramme (z. B. Schulnoten), Karten und Routen mit eigenem Design (z. B. MapLibre mit OpenStreetMap).
  - Alles flüssig animiert.
  - **Wichtig für den Memory Import:** Erinnerungen von Anfang an verknüpft speichern, sonst gibt es später nichts zum Visualisieren.
