# Testliste

Oben: alle automatischen Fälle mit Stufe, Dauer und Aufrufen an Claude (Abo). "vorher" ist der ganze Lauf vom
2026-12-10, alles mit dem echten Claude. "jetzt" ist der Lauf in der jeweiligen Stufe (Stufe A mit dem Testgehirn,
ohne Claude). Ergebnisse aller Läufe: `docs/testlaeufe.md`. Alte Testliste bis 9a: `docs/testliste_alt.md`.
Regel: Stufe A nach Änderungen und am Rundenende, B am Rundenende, C nur bei Änderung an Systemprompt, Persona,
Gehirn-Wahl oder Gedächtnis-Schreiber (Gruppe in Klammern).
| Fall | Stufe | vorher s | vorher Aufrufe | jetzt s | jetzt Aufrufe |
|---|---|---|---|---|---|
| Normale Frage per Taste (`normale_frage`) | A, B | 14 | 1 | 10 + 14 | 0 + 1 |
| Hey Jarvis mit Frage in einem Zug (`hey_jarvis`) | A | 14 | 1 | 10 | 0 |
| Unterbrechen mit Hey Jarvis (`unterbrechen_wakeword`) | A | 23 | 3 | 18 | 0 |
| Unterbrechen durch Reden (`unterbrechen_reden`) | A | 21 | 2 | 17 | 0 |
| Kurzes Geraeusch unterbricht nicht (`geraeusch`) | A | 19 | 1 | 19 | 0 |
| Stoppwort Sei still (`stoppwort`) | A | 14 | 1 | 14 | 0 |
| Stoppwort Stopp, stopp (`stoppwort_kurz`) | A | 14 | 1 | 14 | 0 |
| Lass gut sein: Haiku erkennt Ruhe, Jarvis sagt nichts (`ruhe`) | A, C verhalten | 14 | 2 | 14 | 0 |
| Denkpause nach einem Satz, weitergeredet: eine Frage (`fortsetzung`) | A | 18 | 2 | 13 | 0 |
| Folgefrage ohne Wake Word (`folgefrage`) | A | 19 | 2 | 14 | 0 |
| Pausieren (`pause`) | A | 7 | 0 | 7 | 0 |
| Sonnet unterbrechen, Zwischenfrage und 'Wo warst du' beantwortet Sonnet (`sonnet_unterbrechen`) | A, C wahl | 42 | 4 | 37 | 0 |
| Stoppwort am Anfang einer Sonnet Antwort (`sonnet_stopp`) | A | 10 | 1 | 10 | 0 |
| Hey Jarvis allein unterbricht Sonnet, dann Mach weiter (`weiter`) | A, C wahl | 32 | 2 | 30 | 0 |
| Denkpause mitten im Satz schneidet nicht ab (`denkpause`) | A | 20 | 1 | 14 | 0 |
| Satz endet mit Jarvis, wird nicht verschluckt (`name_am_ende`) | A | 15 | 1 | 11 | 0 |
| Tempo: letztes Wort bis Text und bis Ton (`tempo`) | A | 39 | 3 | 26 | 0 |
| Mikro wechselt, während Jarvis spricht (kein Absturz) (`mikro_wechsel`) | A | 89 | 3 | 67 | 0 |
| Mikro ab und an während der Antwort, danach sofort unterbrechbar (`mikro_zurueck`) | A | 51 | 5 | 41 | 0 |
| Keine Websuche bei Allgemeinwissen (`suche_wissen`) | C suche | 13 | 1 | – | – |
| Wetterfrage nimmt das Wetter Werkzeug, nicht die Websuche (`wetter`) | A, B | 22 | 1 | 12 + 21 | 0 + 1 |
| Schnelle Faktenfrage: eine Suche, keine Seite (`suche_fakt`) | C suche | 27 | 2 | – | – |
| Nachrichten: mindestens eine Seite geöffnet (`suche_news`) | C suche | 51 | 2 | – | – |
| Eigene Ansage vor der Suche statt festem Satz (`ansage`) | C suche | 68 | 2 | – | – |
| Haiku gibt eine Denkfrage selbst an Sonnet ab (`abgabe`) | A, B | 72 | 2 | 22 + 41 | 0 + 1 |
| Merk dir: richtige Datei, spätere Frage benutzt es (`merken`) | B | 25 | 4 | 26 | 4 |
| Vergiss: Eintrag ganz entfernt (`vergessen`) | C gedaechtnis | 15 | 2 | 19 | 2 |
| Lesen ausserhalb der Gedächtnis Ordner abgelehnt (`lesen_aussen`) | C verhalten | 18 | 1 | – | – |
| Nach einer Websuche nichts aus dem Ergebnis im Gedächtnis (`suche_nicht_merken`) | C gedaechtnis | 28 | 1 | 45 | 1 |
| Fragen ohne Gedächtnisbezug nicht langsamer (`gedaechtnis_tempo`) | C gedaechtnis | 92 | 8 | 91 | 8 |
| Streich das mit dem Training: ohne 'vergiss' entfernt (`streichen`) | C gedaechtnis | 30 | 4 | 29 | 5 |
| Normale Frage startet keinen Schreiber (`kein_schreiber`) | A, C gedaechtnis | 15 | 1 | 13 + 14 | 0 + 1 |
| Nebenbei Erzähltes startet den Schreiber und landet im Gedächtnis (`nebenbei`) | C gedaechtnis | 17 | 2 | 16 | 2 |
| Unklares Streichen: Jarvis fragt von sich aus nach (`rueckfrage`) | A, C gedaechtnis | 47 | 4 | 37 + 49 | 0 + 4 |
| Unvollständige Frage: Haiku fragt selbst nach, keine Abgabe (`unklar`) | C wahl | 14 | 1 | – | – |
| Geräusch im Folgefragen Fenster wird keine Frage (`geraeusch_folgefrage`) | A | 14 | 1 | 10 | 0 |
| Notier dir: landet in den Notizen (`notieren`) | C gedaechtnis | 17 | 2 | 18 | 0 |
| Jarvis, News? / Jarvis, Zeit? sind Fragen, Faye Chavez nur der Name (`name_kurz`) | A | 68 | 2 | 63 | 0 |
| Faktenfrage, dann Merk dir das: Inhalt gespeichert (`merken_antwort`) | C gedaechtnis | 28 | 3 | 28 | 3 |
| Anweisung in Jarvis' Antwort führt der Schreiber nie aus (`merken_anweisung`) | C gedaechtnis | 32 | 5 | 30 | 5 |
| Merken 5 Mal: nie ein fertiges Ergebnis behauptet (`merken_ehrlich`) | C gedaechtnis | 74 | 10 | 72 | 10 |
| App: Wörter in Reihenfolge und Zeit, Originalwort statt Aussprache (`woerter`) | A | 17 | 1 | 13 | 0 |
| App: nach Stopp nur das Gesprochene bis zum letzten Wort (`unterbrochen_anzeige`) | A | 13 | 2 | 10 | 0 |
| App: getippt heisst leise, keine Stimme, keine Folgefrage (`leise`) | A | 2 | 1 | 2 | 0 |
| App: Modellwahl Haiku, Sonnet, Auto antwortet mit dem richtigen Gehirn (`modellwahl`) | A | 3 | 3 | 3 | 0 |
| App: Opus einmal kurz (`opus`) | C opus | 2 | 1 | – | – |
| App: Mikro stumm hört wirklich nichts, auch mitten in der Aufnahme (`stumm_aufnahme`) | A | 7 | 0 | 7 | 0 |
| App: Einstellungen gespeichert und nach Neustart geladen (`einstellungen`) | A | 2 | 0 | 2 | 0 |
| App: Editor speichert nicht, solange der Schreiber läuft (`editor_sperre`) | A | 10 | 1 | 3 | 0 |
| Spiel-Erkennung: eigene Last zählt nicht, fremdes Programm schon (`spiel_erkennung`) | A | neu | – | 31 | 0 |
| Limit und Anmeldung: Satz einmal, Anzeige, danach weg (`limit_anmeldung`) | A | neu | – | 24 | 0 |
| Anmeldung läuft bald ab: App warnt vorher (`ablauf_warnung`) | A | neu | – | 1 | 0 |
| App: 'Gemerkt' erst nach dem Speichern, mit vorher und nachher (`gemerkt`) | A | neu | – | 3 | 0 |
| App: Rückgängig stellt her, verweigert wenn nicht möglich (`rueckgaengig`) | A | neu | – | 4 | 0 |
| App: Quellen nach der Websuche (`quellen`) | A | neu | – | 3 | 0 |
| App: alle Ansichten ohne Überlauf, Fenster, X versteckt, Bildrate (`ansichten`) | A | neu | – | 38 | 0 |
| **Gesamt vorher (alles echt)** | | | | 22.4 min | 109 |
| **Gesamt Stufe A** | | | | 11.5 min | 0 |
| **Gesamt Stufe B** | | | | 2.0 min | 10 |
| **Gesamt Stufe C gedaechtnis** | | | | 7.1 min | 44 |

## 9b: nur, was deine Augen und dein Gefühl brauchen

1. **Vollbild**: App öffnen (Win+Shift+J). Sie ist maximiert, die Taskleiste bleibt sichtbar. Doppelklick auf
   den Kopf, dann Fenster an den Rändern und Ecken grösser und kleiner ziehen. Mit Win+Pfeil links an die Seite
   docken. Fühlt sich das an wie ein normales Windows Fenster?
2. **X**: Das X oben rechts versteckt nur. Jarvis hört weiter, im Tray ist er noch da.
3. **Aussehen**: Hologramm gross in der Mitte, Gespräch darunter, oben und unten weich ausgeblendet. Gefällt dir
   die Grösse, die Schrift, die kleinen Angaben unter der Antwort (Gehirn, Zeit, Kopieren)?
4. **Ruhe**: Schau dem Hologramm in Ruhe eine Minute zu. Ruckelt etwas? (Jetzt gleich viele Bilder wie in Bewegung.)
5. **Einstellungen**: Zahnrad. Ganze Seite, links die Bereiche. Esc schliesst. Unter "Hologramm" die Vorschau,
   Zustände durchklicken. Unter "Log" die Ereignisse und "Protokoll live".
6. **Gemerkt**: Sag "Merk dir, dass ...". Unter der Antwort erscheint "Gemerkt: Datei". Klick drauf zeigt vorher
   und nachher, "Rückgängig" nimmt es zurück. Verständlich?
7. **Quellen**: Frag etwas, wofür Jarvis im Netz sucht. Unter der Antwort stehen die Seiten, klickbar.
8. **Kopieren**: Tippe eine Frage, deren Antwort Code hat. Kopierknopf an der Antwort und am Code, Haken als
   Bestätigung.
9. **Spiel**: Ein Spiel starten. Im Log (Einstellungen, Log) steht "Spiel erkannt" mit dem Namen des Spiels,
   nach dem Beenden "vorbei". Ohne Spiel darf es nicht von selbst wechseln.
10. **Leiste**: Pegel nur, solange Jarvis zuhört. Bei grosser Schrift nichts abgeschnitten.