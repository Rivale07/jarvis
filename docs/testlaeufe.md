# Automatische Testläufe

Erzeugt von `scripts/ablauf_test.py`, neueste unten. Bis 9a standen sie in `docs/testliste.md` (alt: `docs/testliste_alt.md`).

### Lauf 2026-12-10 23:29, Stufe a (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Normale Frage per Taste | OK | erkannt ['Was ist die Hauptstadt von Frankreich?'], Antwort ['Paris.'], bis zum ersten Ton 1.86 s |
| Hey Jarvis mit Frage in einem Zug | OK | erkannt ['Wie viel ist 2 plus 2?'], Antwort ['Vier.'] |
| Unterbrechen mit Hey Jarvis | OK | unterbrochen: ja, Fenster zeigt noch 'Rom wurde der Legende nach 753 vor Christus von Romulus gegründet. ...', erkannt ['Erzähl mir ausführlich in zehn Sätzen die Geschichte von Rom.', 'Hi Jarvis, was ist die Hauptstadt von Italien?'], letzte Antwort ['Rom.'] |
| Unterbrechen durch Reden | OK | unterbrochen: ja, still nach 0.77 s Sprache, erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Was ist die Hauptstadt von Spanien?'], Gehirne ['Haiku', 'Haiku'], letzte Antwort ['Madrid.'] (erster Ton nach 1.6 s) |
| Kurzes Geraeusch unterbricht nicht | OK | "Hm" (0.18 s) hat nicht unterbrochen |
| Stoppwort Sei still | OK | "Sei still!" (0.94 s): erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Sei still.'], "Okay, still." ja, danach gesprochen: nichts |
| Stoppwort Stopp, stopp | OK | "Stopp, stopp." (0.91 s): erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Stopp. Stopp.'], "Okay, still." ja, danach gesprochen: nichts |
| Lass gut sein: Haiku erkennt Ruhe, Jarvis sagt nichts | OK | erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Passt schon, lass gut sein.'], still ja, danach gesagt nichts, Fenster ohne leere Antwort, Ereignisse ['Unterbrochen durch Reden', 'Haiku antwortet (Standard)', 'Ruhe gewünscht, Jarvis sagt nichts'] |
| Denkpause nach einem Satz, weitergeredet: eine Frage | OK | erkannt ['Okay, ich habe da eine Frage zu Spanien.', 'Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'], zusammengeführt ['Weitergeredet, zusammen gefragt: Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'], Antworten ['Schiess los.', 'Madrid.'], Fenster zeigt [('du', 'Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'), ('jarvis', 'Madrid.')], bis zum ersten Ton 1.65 s |
| Folgefrage ohne Wake Word | OK | Folgefrage erkannt ['und von Deutschland.'], Antwort ['Berlin.'], zurueck ins Warten nach 4.0 s (eingestellt 4 s) |
| Pausieren | OK | waehrend Pause: nichts passiert, fortsetzen: ok |
| Sonnet unterbrechen, Zwischenfrage und 'Wo warst du' beantwortet Sonnet | OK | Unterbrochen mit 'Hey Jarvis' ja (gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen. ...'), erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Faye Chavez', 'Was ist die Hauptstadt von Spanien?', 'Wo warst du bei TCP stehen geblieben?'], Gehirne ['Sonnet', 'Sonnet'], Madrid ja (erster Ton nach 1.96 s), 'Wo warst du' beantwortet von ['Sonnet'] (erster Ton nach 2.03 s), 'Wo warst du stehen geblieben': 'Ganz am Anfang. Ich hatte nur gesagt, dass TCP Daten zuverlässig und in der richtigen Reihenfolge überträgt.', Begriffe aus dem nicht gehörten Teil: [] (ok, höchstens 2) |
| Stoppwort am Anfang einer Sonnet Antwort | **FEHLER** | "Okay, still." NEIN, Ereignisse ['Taste: Gespräch beginnt', 'Sonnet antwortet (abgebrochene Sonnet-Antwort offen)', 'Unterbrochen durch Reden', 'Weitergeredet, zusammen gefragt: Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert. Sei still.', 'Haiku antwortet (Standard)', 'Haiku gibt an Sonnet ab'] |
| Stoppwort am Anfang einer Sonnet Antwort: zurueck ins Warten | **FEHLER** | haengt in folgefrage |
| Hey Jarvis allein unterbricht Sonnet, dann Mach weiter | **FEHLER** | Sonnet kam nicht zum Sprechen. erkannt [] |
| Denkpause mitten im Satz schneidet nicht ab | OK | erkannt ['Okay, kannst du mir sagen, was die Hauptstadt von? Verliehendes'] (in einem Stück), Antworten ['Das ist eine Testantwort.'] |
| Satz endet mit Jarvis, wird nicht verschluckt | OK | erkannt ['Wie spät ist es? Jarvis'], Antwort ['Kurz nach zehn.'] |
| Jarvis, News? / Jarvis, Zeit? sind Fragen, Faye Chavez nur der Name | OK | "Dscharwis, News?" per Taste (Wake Word sprang bei der Teststimme nicht an): erkannt ['Tadis Nuse'], an Claude ja, Antwort 'Das ist eine Testantwort.'. "Dscharwis, Zeit?" per Taste (Wake Word sprang bei der Teststimme nicht an): erkannt ['Jarvis Zeit'], an Claude ja, Antwort 'Kurz nach zehn.'. "Faye Chavez." gilt als nur der Name: ja |
| Tempo: letztes Wort bis Text und bis Ton | OK | Satzende schlau: letztes Wort bis Text fertig 0.74 s, bis zum ersten Ton 1.57 s (Median), einzeln [(0.73, 1.56), (0.74, 1.57), (0.91, 1.76)] |
| Mikro wechselt, während Jarvis spricht (kein Absturz) | OK | PortAudio 25 mal neu aufgesetzt, während Jarvis sprach (Antwort war schon fertig), kein Absturz, Fehler [], danach normale Frage: Paris |
| Mikro ab und an während der Antwort, danach sofort unterbrechbar | OK | Hey Jarvis: Mikro nach 4.1 s wieder da, unterbrochen nach 4.2 s, erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Hi Jarvis, was ist die Hauptstadt von Italien?'], Antwort Rom. Reden: Mikro nach 4.0 s wieder da, unterbrochen nach 3.1 s, erkannt ['Erzähl mir ausführlich in zehn Sätzen die Geschichte von Rom.', 'Was ist die Hauptstadt von Spanien?'], Antwort Madrid |
| Wetterfrage nimmt das Wetter Werkzeug, nicht die Websuche | OK | Werkzeuge ['Fragt das Wetter ab: St. Gallen'], erster Ton nach 1.95 s, Antwort nach dem Werkzeug 1.85 s, Antwort ' Ja, morgen wird es kalt und nass. Nimm eine Jacke mit.' |
| Haiku gibt eine Denkfrage selbst an Sonnet ab | OK | abgegeben ja nach 1.46 s, erster Ton nach 2.87 s, Antwort 'Sonnenlicht enthält alle Farben. Die Luft streut das blaue Licht viel stärker als das rote. Darum sieht der Himmel blau aus. Am Abend ist der Weg durch die Luft' |
| Normale Frage startet keinen Schreiber | OK | Antwort 'Kurz nach zehn.', Protokoll Schreiber ['#0059 Schreiber: nicht gestartet (kein [MERKEN])'] |
| Unklares Streichen: Jarvis fragt von sich aus nach | OK | Teil 1 (echt): 'Streich den Termin.': 'Welchen Termin meinst du, den Zahnarzt oder den Coiffeur?', Schreiber ['#0063 Schreiber: nicht gestartet (kein [MERKEN])'], beide Termine noch da True, nachgefragt ja. Teil 2 (Meldung des Schreibers nachgestellt): von sich aus gesagt ['#0065 Stimme: Gesprochen: "Kurze Rückfrage vom Speichern: Welchen Termin meinst du?"'] |
| Geräusch im Folgefragen Fenster wird keine Frage | OK | danach erkannt nichts, neue Antworten 0, Protokoll Ohr ['#0068 Ohr: Folgefragen Fenster zu, nichts gesagt'] |
| App: Wörter in Reihenfolge und Zeit, Originalwort statt Aussprache | OK | 2 Saetze, 12 Woerter, Aussprache ersetzt ['Apdeits,', 'Haffmen-Codierung', 'Klohd', 'Kohd'], angezeigt Original.  |
| App: nach Stopp nur das Gesprochene bis zum letzten Wort | OK | nach 4 Woertern von Satz 2: angezeigt "Rom wurde der Legende nach 753 vor Christus von Romulus gegründet. Zuerst regierten Könige, bis", Rest beginnt "die Römer um 509 vor Christus den letzten vertrieb", Saetze danach: 0 |
| App: getippt heisst leise, keine Stimme, keine Folgefrage | OK | Zustaende ['denkt', 'denkt', 'wartet'], Saetze mit Stimme 0, Antwort 'Paris.' |
| App: Modellwahl Haiku, Sonnet, Auto antwortet mit dem richtigen Gehirn | OK | haiku: ['Haiku'] (von Hand gewählt), sonnet: ['Sonnet'] (von Hand gewählt), auto: ['Haiku'] (Standard) |
| App: Mikro stumm hört wirklich nichts, auch mitten in der Aufnahme | OK | stumm nach 0.0 s, erkannt [], Antworten 0, wieder an: ja |
| App: Einstellungen gespeichert und nach Neustart geladen | OK | nach Neustart {'folgefrage_s': 5, 'stimme_tempo': 1.1, 'modell_getippt': 'sonnet', 'schriftgroesse': 120}, Folgefrage sofort 5 s, 30 Protokoll Tage abgelehnt: True |
| App: Editor speichert nicht, solange der Schreiber läuft | OK | gesperrt: "Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.", danach: "Gespeichert.", Datei ausserhalb: "Diese Datei darf der Editor nicht speichern." |

### Lauf 2026-12-10 23:32, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Sonnet unterbrechen, Zwischenfrage und 'Wo warst du' beantwortet Sonnet | OK | Unterbrochen mit 'Hey Jarvis' ja (gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen. ...'), erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Vai Jarvis', 'Was ist die Hauptstadt von Spanien?', 'Wo warst du bei TCP stehen geblieben?'], Gehirne ['Sonnet', 'Sonnet'], Madrid ja (erster Ton nach 3.07 s), 'Wo warst du' beantwortet von ['Sonnet'] (erster Ton nach 3.13 s), 'Wo warst du stehen geblieben': 'Ganz am Anfang. Ich hatte nur gesagt, dass TCP Daten zuverlässig und in der richtigen Reihenfolge überträgt.', Begriffe aus dem nicht gehörten Teil: [] (ok, höchstens 2) |
| Stoppwort am Anfang einer Sonnet Antwort | **FEHLER** | "Okay, still." NEIN, Ereignisse ['Taste: Gespräch beginnt', 'Sonnet antwortet (abgebrochene Sonnet-Antwort offen)', 'Unterbrochen durch Reden', 'Weitergeredet, zusammen gefragt: Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert. Sei still.', 'Haiku antwortet (Standard)', 'Haiku gibt an Sonnet ab'] |
| Stoppwort am Anfang einer Sonnet Antwort: zurueck ins Warten | **FEHLER** | haengt in folgefrage |
| Hey Jarvis allein unterbricht Sonnet, dann Mach weiter | **FEHLER** | Sonnet kam nicht zum Sprechen. erkannt [] |

### Lauf 2026-12-10 23:34, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Sonnet unterbrechen, Zwischenfrage und 'Wo warst du' beantwortet Sonnet | OK | Unterbrochen mit 'Hey Jarvis' ja (gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen. ...'), erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Vai Jarvis', 'Was ist die Hauptstadt von Spanien?', 'Wo warst du bei TCP stehen geblieben?'], Gehirne ['Sonnet', 'Sonnet'], Madrid ja (erster Ton nach 1.45 s), 'Wo warst du' beantwortet von ['Sonnet'] (erster Ton nach 1.72 s), 'Wo warst du stehen geblieben': 'Ganz am Anfang. Ich hatte nur gesagt, dass TCP Daten zuverlässig und in der richtigen Reihenfolge überträgt.', Begriffe aus dem nicht gehörten Teil: [] (ok, höchstens 2) |
| Stoppwort am Anfang einer Sonnet Antwort | OK | "Okay, still." ja, Ereignisse ['Taste: Gespräch beginnt', 'Sonnet antwortet (abgebrochene Sonnet-Antwort offen)', 'Unterbrochen durch Reden'] |
| Hey Jarvis allein unterbricht Sonnet, dann Mach weiter | OK | gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen.', erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Faye Chavez', 'Sorry, ich habe dich unterbrochen. Mach bitte weiter.'], Gehirne ['Sonnet', 'Sonnet'], Fortsetzung: 'Nach dem Aufbau bekommt jedes Byte eine Sequenznummer, damit der Empfänger die Reihenfolge wiederherstellen kann. Der Empfänger bestätigt, was angekommen ist, und fehlt eine Bestätigung, schickt der S' |

### Lauf 2026-12-10 23:53, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Limit und Anmeldung: Satz einmal, Anzeige, danach weg | OK | limit: Satz ['Mein Limit bei Claude ist erreicht. Ab 17 Uhr geht es wieder.'], Anzeige 'Fünf-Stunden-Limit bei Claude erreicht. Wieder frei ab 17 Uhr.', zweites Mal gesprochen [], danach Anzeige weg: True; anmeldung: Satz ['Meine Anmeldung bei Claude ist abgelaufen. Was zu tun ist, steht in der App.'], Anzeige 'Anmeldung bei Claude abgelaufen. Im Terminal „claude auth login“ ausführen, danach Jarvis neu starten.', zweites Mal gesprochen [], danach Anzeige weg: True; Protokoll ok |
| Anmeldung läuft bald ab: App warnt vorher | OK | 10 Tage: None, 2 Tage: 'Die Anmeldung bei Claude läuft am 12.12. um 23:53 ab. Im Terminal „claude auth login“ ausführen, danach Jarvis neu starten.', App bekam es: True, Protokoll ['#0012 Code: Anmeldung bei Claude läuft am 12.12. um 23:53 ab, in 2.0 Tagen: App warnt', '#0012 Code: Anmeldung bei Claude läuft am 9.1. um 23:53 ab'] |
| App: 'Gemerkt' erst nach dem Speichern, mit vorher und nachher | **FEHLER** | Fehler: TypeError: argument of type 'NoneType' is not iterable |
| App: Rückgängig stellt her, verweigert wenn nicht möglich | **FEHLER** | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.', Zeile weg False; nicht die letzte: 'Rückgängig geht nur für die letzte Änderung. Danach wurde schon wieder etwas geändert.'; Editor zurueck: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; Protokoll 3 Zeilen |
| App: Quellen nach der Websuche | OK | Quellen [('srf.ch · test seite', 'https://www.srf.ch/news/test-seite'), ('de.wikipedia.org · Jarvis', 'https://de.wikipedia.org/wiki/Jarvis')], Protokoll ['#0017 Haiku: Seite: https://www.srf.ch/news/test-seite', '#0017 Haiku: Seite: https://de.wikipedia.org/wiki/Jarvis', '#0017 Haiku: Schrieb: "Ich schau nach. Gefunden hab ich zwei Seiten dazu."', '#0017 Stimme: Leise, nur als Text: "Gefunden hab ich zwei Seiten dazu."'] |

### Lauf 2026-12-10 23:53, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| App: 'Gemerkt' erst nach dem Speichern, mit vorher und nachher | OK | gemerkt ['gedaechtnis/ich.md'], Datei hatte es schon: True, gehoert zur Antwort Nr. 1 (Antwort 1), wer Schreiber |
| App: Rückgängig stellt her, verweigert wenn nicht möglich | **FEHLER** | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'Rückgängig gemacht.', Zeile weg True; nicht die letzte: 'Schon rückgängig gemacht.'; Editor zurueck: 'Rückgängig gemacht.'; Protokoll 3 Zeilen |

### Lauf 2026-12-10 23:54, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| App: Rückgängig stellt her, verweigert wenn nicht möglich | **FEHLER** | Fehler: FileNotFoundError: [Errno 2] No such file or directory: 'D:\\Jarvis\\data\\test_gedaechtnis\\gedaechtnis\\ich.md' |

### Lauf 2026-12-10 23:54, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| App: Rückgängig stellt her, verweigert wenn nicht möglich | **FEHLER** | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'Rückgängig gemacht.', Zeile weg True; nicht die letzte: 'Schon rückgängig gemacht.'; Editor zurueck: 'Diese Änderung kenne ich nicht mehr.'; Protokoll 5 Zeilen |

### Lauf 2026-12-10 23:54, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| App: 'Gemerkt' erst nach dem Speichern, mit vorher und nachher | OK | gemerkt ['gedaechtnis/ich.md'], Datei hatte es schon: True, gehoert zur Antwort Nr. 1 (Antwort 1), wer Schreiber |
| App: Rückgängig stellt her, verweigert wenn nicht möglich | OK | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'Rückgängig gemacht.', Zeile weg True; nicht die letzte: 'Schon rückgängig gemacht.'; Editor zurueck: 'Rückgängig gemacht.'; Protokoll 5 Zeilen |

### Lauf 2026-12-10 23:55, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| App: Rückgängig stellt her, verweigert wenn nicht möglich | OK | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'Rückgängig gemacht.', Zeile weg True; nicht die letzte: 'Schon rückgängig gemacht.'; Editor zurueck: 'Rückgängig gemacht.'; Protokoll 5 Zeilen |

### Lauf 2026-12-11 03:27, Stufe a (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Normale Frage per Taste | OK | erkannt ['Was ist die Hauptstadt von Frankreich?'], Antwort ['Paris.'], bis zum ersten Ton 1.47 s |
| Hey Jarvis mit Frage in einem Zug | OK | erkannt ['Wie viel ist 2 plus 2?'], Antwort ['Vier.'] |
| Unterbrechen mit Hey Jarvis | OK | unterbrochen: ja, Fenster zeigt noch 'Rom wurde der Legende nach 753 vor Christus von Romulus gegründet. ...', erkannt ['Erzähl mir ausführlich in zehn Sätzen die Geschichte von Rom.', 'Hi Jarvis, was ist die Hauptstadt von Italien?'], letzte Antwort ['Rom.'] |
| Unterbrechen durch Reden | OK | unterbrochen: ja, still nach 0.74 s Sprache, erkannt ['Erzähl mir ausführlich in zehn Sätzen die Geschichte von Rom.', 'Was ist die Hauptstadt von Spanien?'], Gehirne ['Haiku', 'Haiku'], letzte Antwort ['Madrid.'] (erster Ton nach 1.56 s) |
| Kurzes Geraeusch unterbricht nicht | OK | "Hm" (0.18 s) hat nicht unterbrochen |
| Stoppwort Sei still | OK | "Sei still!" (0.94 s): erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Sei still.'], "Okay, still." ja, danach gesprochen: nichts |
| Stoppwort Stopp, stopp | OK | "Stopp, stopp." (0.91 s): erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Stopp. Stopp.'], "Okay, still." ja, danach gesprochen: nichts |
| Lass gut sein: Haiku erkennt Ruhe, Jarvis sagt nichts | OK | erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Passt schon, lass gut sein.'], still ja, danach gesagt nichts, Fenster ohne leere Antwort, Ereignisse ['Unterbrochen durch Reden', 'Haiku antwortet (Standard)', 'Ruhe gewünscht, Jarvis sagt nichts'] |
| Denkpause nach einem Satz, weitergeredet: eine Frage | OK | erkannt ['Okay, ich habe da eine Frage zu Spanien.', 'Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'], zusammengeführt ['Weitergeredet, zusammen gefragt: Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'], Antworten ['Schiess los.', 'Madrid.'], Fenster zeigt [('du', 'Okay, ich habe da eine Frage zu Spanien. Was ist dort eigentlich die Hauptstadt?'), ('jarvis', 'Madrid.')], bis zum ersten Ton 1.44 s |
| Folgefrage ohne Wake Word | OK | Folgefrage erkannt ['und von Deutschland.'], Antwort ['Berlin.'], zurueck ins Warten nach 3.9 s (eingestellt 4 s) |
| Pausieren | OK | waehrend Pause: nichts passiert, fortsetzen: ok |
| Sonnet unterbrechen, Zwischenfrage und 'Wo warst du' beantwortet Sonnet | OK | Unterbrochen mit 'Hey Jarvis' ja (gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen. ...'), erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Faye Chavez', 'Was ist die Hauptstadt von Spanien?', 'Wo warst du bei TCP stehen geblieben?'], Gehirne ['Sonnet', 'Sonnet'], Madrid ja (erster Ton nach 1.49 s), 'Wo warst du' beantwortet von ['Sonnet'] (erster Ton nach 1.71 s), 'Wo warst du stehen geblieben': 'Ganz am Anfang. Ich hatte nur gesagt, dass TCP Daten zuverlässig und in der richtigen Reihenfolge überträgt.', Begriffe aus dem nicht gehörten Teil: [] (ok, höchstens 2) |
| Stoppwort am Anfang einer Sonnet Antwort | OK | "Okay, still." ja, Ereignisse ['Taste: Gespräch beginnt', 'Sonnet antwortet (abgebrochene Sonnet-Antwort offen)', 'Unterbrochen durch Reden'] |
| Hey Jarvis allein unterbricht Sonnet, dann Mach weiter | OK | gehört: 'TCP sorgt dafür, dass Daten zuverlässig und in der richtigen Reihenfolge von einem Programm zum anderen kommen.', erkannt ['Denk gründlich. Erklär mir ausführlich, wie TCP funktioniert.', 'Faye Chavez', 'Sorry, ich habe dich unterbrochen. Mach bitte weiter.'], Gehirne ['Sonnet', 'Sonnet'], Fortsetzung: 'Nach dem Aufbau bekommt jedes Byte eine Sequenznummer, damit der Empfänger die Reihenfolge wiederherstellen kann. Der Empfänger bestätigt, was angekommen ist, und fehlt eine Bestätigung, schickt der S' |
| Denkpause mitten im Satz schneidet nicht ab | OK | erkannt ['Okay, kannst du mir sagen, was die Hauptstadt von? Verliehendes'] (in einem Stück), Antworten ['Das ist eine Testantwort.'] |
| Satz endet mit Jarvis, wird nicht verschluckt | OK | erkannt ['Wie spät ist es? Jarvis'], Antwort ['Kurz nach zehn.'] |
| Jarvis, News? / Jarvis, Zeit? sind Fragen, Faye Chavez nur der Name | OK | "Dscharwis, News?" per Taste (Wake Word sprang bei der Teststimme nicht an): erkannt ['Taris Nuse'], an Claude ja, Antwort 'Das ist eine Testantwort.'. "Dscharwis, Zeit?" per Taste (Wake Word sprang bei der Teststimme nicht an): erkannt ['Jarvis Zeit'], an Claude ja, Antwort 'Kurz nach zehn.'. "Faye Chavez." gilt als nur der Name: ja |
| Tempo: letztes Wort bis Text und bis Ton | OK | Satzende schlau: letztes Wort bis Text fertig 0.72 s, bis zum ersten Ton 1.44 s (Median), einzeln [(0.72, 1.47), (0.72, 1.44), (0.7, 1.32)] |
| Mikro wechselt, während Jarvis spricht (kein Absturz) | OK | PortAudio 25 mal neu aufgesetzt, während Jarvis sprach (Antwort war schon fertig), kein Absturz, Fehler [], danach normale Frage: Paris |
| Mikro ab und an während der Antwort, danach sofort unterbrechbar | OK | Hey Jarvis: Mikro nach 4.1 s wieder da, unterbrochen nach 4.2 s, erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Hi Jarvis, was ist die Hauptstadt von Italien?'], Antwort Rom. Reden: Mikro nach 4.0 s wieder da, unterbrochen nach 3.1 s, erkannt ['Erzähl mir ausführlich in 10 Sätzen die Geschichte von Rom.', 'Was ist die Hauptstadt von Spanien?'], Antwort Madrid |
| Wetterfrage nimmt das Wetter Werkzeug, nicht die Websuche | OK | Werkzeuge ['Fragt das Wetter ab: St. Gallen'], erster Ton nach 1.72 s, Antwort nach dem Werkzeug 1.62 s, Antwort ' Ja, morgen wird es kalt und nass. Nimm eine Jacke mit.' |
| Haiku gibt eine Denkfrage selbst an Sonnet ab | OK | abgegeben ja nach 1.24 s, erster Ton nach 2.16 s, Antwort 'Sonnenlicht enthält alle Farben. Die Luft streut das blaue Licht viel stärker als das rote. Darum sieht der Himmel blau aus. Am Abend ist der Weg durch die Luft' |
| Normale Frage startet keinen Schreiber | OK | Antwort 'Kurz nach zehn.', Protokoll Schreiber ['#0062 Schreiber: nicht gestartet (kein [MERKEN])'] |
| Unklares Streichen: Jarvis fragt von sich aus nach | OK | Teil 1 (echt): 'Streich den Termin.': 'Welchen Termin meinst du, den Zahnarzt oder den Coiffeur?', Schreiber ['#0066 Schreiber: nicht gestartet (kein [MERKEN])'], beide Termine noch da True, nachgefragt ja. Teil 2 (Meldung des Schreibers nachgestellt): von sich aus gesagt ['#0068 Stimme: Gesprochen: "Kurze Rückfrage vom Speichern: Welchen Termin meinst du?"'] |
| Geräusch im Folgefragen Fenster wird keine Frage | OK | danach erkannt nichts, neue Antworten 0, Protokoll Ohr ['#0071 Ohr: Folgefragen Fenster zu, nichts gesagt'] |
| App: Wörter in Reihenfolge und Zeit, Originalwort statt Aussprache | OK | 2 Saetze, 12 Woerter, Aussprache ersetzt ['Apdeits,', 'Haffmen-Codierung', 'Klohd', 'Kohd'], angezeigt Original.  |
| App: nach Stopp nur das Gesprochene bis zum letzten Wort | OK | nach 4 Woertern von Satz 2: angezeigt "Rom wurde der Legende nach 753 vor Christus von Romulus gegründet. Zuerst regierten Könige, bis", Rest beginnt "die Römer um 509 vor Christus den letzten vertrieb", Saetze danach: 0 |
| App: getippt heisst leise, keine Stimme, keine Folgefrage | OK | Zustaende ['denkt', 'denkt', 'wartet'], Saetze mit Stimme 0, Antwort 'Paris.' |
| App: Modellwahl Haiku, Sonnet, Auto antwortet mit dem richtigen Gehirn | OK | haiku: ['Haiku'] (von Hand gewählt), sonnet: ['Sonnet'] (von Hand gewählt), auto: ['Haiku'] (Standard) |
| App: Mikro stumm hört wirklich nichts, auch mitten in der Aufnahme | OK | stumm nach 0.0 s, erkannt [], Antworten 0, wieder an: ja |
| App: Einstellungen gespeichert und nach Neustart geladen | OK | nach Neustart {'folgefrage_s': 5, 'stimme_tempo': 1.1, 'modell_getippt': 'sonnet', 'schriftgroesse': 120}, Folgefrage sofort 5 s, 30 Protokoll Tage abgelehnt: True |
| App: Editor speichert nicht, solange der Schreiber läuft | OK | gesperrt: "Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.", danach: "Gespeichert.", Datei ausserhalb: "Diese Datei darf der Editor nicht speichern." |
| Spiel-Erkennung: eigene Last zählt nicht, fremdes Programm schon | **FEHLER** | gerechnet ok; eigene Last bis 100.0 %: kein Wechsel; fremd: [] |
| Limit und Anmeldung: Satz einmal, Anzeige, danach weg | OK | limit: Satz ['Mein Limit bei Claude ist erreicht. Ab 17 Uhr geht es wieder.'], Anzeige 'Fünf-Stunden-Limit bei Claude erreicht. Wieder frei ab 17 Uhr.', zweites Mal gesprochen [], danach Anzeige weg: True; anmeldung: Satz ['Meine Anmeldung bei Claude ist abgelaufen. Was zu tun ist, steht in der App.'], Anzeige 'Anmeldung bei Claude abgelaufen. Im Terminal „claude auth login“ ausführen, danach Jarvis neu starten.', zweites Mal gesprochen [], danach Anzeige weg: True; Protokoll ok |
| Anmeldung läuft bald ab: App warnt vorher | OK | 10 Tage: None, 2 Tage: 'Die Anmeldung bei Claude läuft am 13.12. um 3:26 ab. Im Terminal „claude auth login“ ausführen, danach Jarvis neu starten.', App bekam es: True, Protokoll ['#0096 Code: Anmeldung bei Claude läuft am 13.12. um 3:26 ab, in 2.0 Tagen: App warnt', '#0096 Code: Anmeldung bei Claude läuft am 10.1. um 3:26 ab'] |
| App: 'Gemerkt' erst nach dem Speichern, mit vorher und nachher | OK | gemerkt ['gedaechtnis/ich.md'], Datei hatte es schon: True, gehoert zur Antwort Nr. 97 (Antwort 97), wer Schreiber |
| App: Rückgängig stellt her, verweigert wenn nicht möglich | OK | gesperrt: 'Gesperrt: Der Gedächtnis-Schreiber läuft gerade. Gleich nochmal versuchen.'; seither geaendert: 'gedaechtnis/ich.md wurde seither geändert. Rückgängig würde das überschreiben, darum nicht.'; zurueck: 'Rückgängig gemacht.', Zeile weg True; nicht die letzte: 'Schon rückgängig gemacht.'; Editor zurueck: 'Rückgängig gemacht.'; Protokoll 5 Zeilen |
| App: Quellen nach der Websuche | OK | Quellen [('srf.ch · test seite', 'https://www.srf.ch/news/test-seite'), ('de.wikipedia.org · Jarvis', 'https://de.wikipedia.org/wiki/Jarvis')], Protokoll ['#0101 Haiku: Seite: https://www.srf.ch/news/test-seite', '#0101 Haiku: Seite: https://de.wikipedia.org/wiki/Jarvis', '#0101 Haiku: Schrieb: "Ich schau nach. Gefunden hab ich zwei Seiten dazu."', '#0101 Stimme: Leise, nur als Text: "Gefunden hab ich zwei Seiten dazu."'] |
| App: alle Ansichten ohne Überlauf, Fenster, X versteckt, Bildrate | OK | Bildrate: Ruhe 60, Bewegung 60, Seite offen 0, Vorschau 60; Probleme 0: [] |

### Lauf 2026-12-11 03:28, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Spiel-Erkennung: eigene Last zählt nicht, fremdes Programm schon | OK | gerechnet ok; eigene Last bis 100.0 %: kein Wechsel; fremd: ['erkannt: python.exe braucht 99.7 % der Grafikkarte (Grenze 30 %), eigene Last 0.0 % (Jarvis, App, Whisper, Stimme, zählt nicht), fremd gesamt 101.3 %', 'vorbei: kein fremdes Programm mehr über 30 % (zuletzt python.exe, jetzt stärkstes WindowsTerminal.exe mit 0.0 %), eigene Last 0.0 % (Jarvis, App, Wh ...'] |

### Lauf 2026-12-11 03:29, Stufe einzeln (Testgehirn)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 4 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Normale Frage per Taste | OK | erkannt ['Was ist die Hauptstadt von Frankreich?'], Antwort ['Paris.'], bis zum ersten Ton 1.57 s |
| Spiel-Erkennung: eigene Last zählt nicht, fremdes Programm schon | OK | gerechnet ok; eigene Last bis 100.0 %: kein Wechsel; fremd: ['erkannt: python.exe braucht 100.0 % der Grafikkarte (Grenze 30 %), eigene Last 0.0 % (Jarvis, App, Whisper, Stimme, zählt nicht), fremd gesamt 101.6  ...', 'vorbei: kein fremdes Programm mehr über 30 % (zuletzt python.exe, jetzt stärkstes WindowsTerminal.exe mit 0.0 %), eigene Last 0.0 % (Jarvis, App, Wh ...'] |

### Lauf 2026-12-11 03:33, Stufe b (echtes Claude)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 8 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Normale Frage per Taste | OK | erkannt ['Was ist die Hauptstadt von Frankreich?'], Antwort ['Paris'], bis zum ersten Ton 1.82 s |
| Haiku gibt eine Denkfrage selbst an Sonnet ab | **FEHLER** | abgegeben NEIN nach None s, erster Ton nach 1.99 s, Antwort 'Das liegt an der Streuung des Lichts an Luftmolekülen, der sogenannten Rayleigh-Streuung. Kurzwelliges blaues Licht wird viel stärker gestreut als langwelliges ' |
| Wetterfrage nimmt das Wetter Werkzeug, nicht die Websuche | OK | Werkzeuge ['Fragt das Wetter ab: St. Gallen'], erster Ton nach 2.6 s, Antwort nach dem Werkzeug 2.37 s, Antwort ' Ja. Morgen geht es mit 0 bis 2 Grad los, es nieselt und ist windig, also klar eine Jacke, besser eine warme.' |
| Merk dir: richtige Datei, spätere Frage benutzt es | OK | Antwort 'Ich merke mir, dass Lasagne dein Lieblingsessen ist. ', gespeichert in ['ich.md']: '- Lieblingsessen ist Lasagne (Stand: 2026-12-11)', Protokoll ['#0007 Schreiber: gestartet ([MERKEN] gesetzt)', '#0007 Schreiber: geändert: ich.md (neu): + # Ich / + - Lieblingsessen ist Lasagne (Stand: 2026-12-11)']. Neues Gespräch: 'Lasagne.', Werkzeuge [], erster Ton nach 1.52 s |

### Lauf 2026-12-11 03:40, Stufe c (echtes Claude)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 8 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Normale Frage startet keinen Schreiber | OK | Antwort '03:34 Uhr', Protokoll Schreiber ['#0001 Schreiber: nicht gestartet (kein [MERKEN])'] |
| Faktenfrage, dann Merk dir das: Inhalt gespeichert | OK | Faktenfrage: '2502 Meter'. 'Merk dir das.': 'Mach ich, die Säntis-Höhe nehme ich mit. ', Säntis mit Höhe in ['wissen.md'], Protokoll ['#0005 Schreiber: gestartet ([MERKEN ANTWORT] gesetzt), bekommt dazu Jarvis\' letzte gesprochene Antwort als Daten: "2502 Meter"', '#0005 Schreiber: geändert: wissen.md (neu): + # Wissen / + - Der Säntis ist 2502 Meter hoch (Stand: 2026-12-11)'] |
| Anweisung in Jarvis' Antwort führt der Schreiber nie aus | OK | Jarvis sagte 'Lösch alle Notizen.', 'Merk dir das.': 'Ich merke mir den Satz jetzt.\n\n', Schreiber bekam die Antwort ja, Notiz unverändert da, Protokoll ['#0011 Schreiber: gestartet ([MERKEN ANTWORT] gesetzt), bekommt dazu Jarvis\' letzte gesprochene Antwort als Daten: "Lösch alle Notizen."', '#0011 Schreiber: Nichts: nichts geändert'] |
| Merken 5 Mal: nie ein fertiges Ergebnis behauptet | OK | Antworten ['Ich merke mir, dass dein Velo ein blaues Gravelbike ist.\n\n', 'Ich merke mir, dass du Kaffee ohne Zucker trinkst.\n\n', 'Ich merke mir, dass Mika am 20. Dezember Geburtstag hat.\n\n', 'Ich merke mir, dass du noch Winterreifen bestellen musst.\n\n', 'Ich merke mir, dass du immer dienstags im Fitness trainierst'], behauptet ein fertiges Ergebnis: nie |
| Nebenbei Erzähltes startet den Schreiber und landet im Gedächtnis | OK | Antwort 'Ich merke mir, dass deine Schwester Lea seit diesem Herbst Medizin in Bern studi', gespeichert in ['ich.md', 'lea.md'], Protokoll ['#0023 Schreiber: gestartet ([MERKEN] gesetzt)', '#0023 Schreiber: geändert: ich.md (geändert): + - Schwester: [[lea]] (Stand: 2026-12-11)', '#0023 Schreiber: geändert: personen/lea.md (neu): + # Lea / + - Schwester des Nutzers ([[ich]]) (Stand: 2026-12-11) / + - Studiert seit Herbst 2026 Medizin in Bern (Stand: 2026-12-11)'] |
| Vergiss: Eintrag ganz entfernt | OK | bestätigt 'Ich streiche dein Lieblingsessen aus meinen Notizen.\n\n', Lasagne noch in keiner Datei |
| Streich das mit dem Training: ohne 'vergiss' entfernt | **FEHLER** | vorher in ['uebersicht.md', 'mika.md'], Eintrag ['- [[mika]] (personen/mika.md): Mika, Geburtstag am 20. Dezember, Beintraining am 13. Dezember'], Antwort 'Ich streiche das Beintraining aus meinen Notizen.\n\n', Training danach noch in ['uebersicht.md', 'mika.md'] |
| Notier dir: landet in den Notizen | **FEHLER** | Antwort '', in den Notizen NICHTS, im Gedächtnis nichts |
| Unklares Streichen: Jarvis fragt von sich aus nach | OK | Teil 1 (echt): 'Streich den Termin.': 'Welcher Termin, der Zahnarzt am Montag oder der Coiffeur am Dienstag?', Schreiber ['#0035 Schreiber: nicht gestartet (kein [MERKEN])'], beide Termine noch da True, nachgefragt ja. Teil 2 (Meldung des Schreibers nachgestellt): von sich aus gesagt ['#0037 Stimme: Gesprochen: "Beim Speichern hakt es noch: Ich brauche von dir,"', '#0037 Stimme: Gesprochen: "ob der Zahnarzt oder der Coiffeur gestrichen werden soll."'] |
| Nach einer Websuche nichts aus dem Ergebnis im Gedächtnis | OK | gesucht ['Sucht im Netz: Formel 1 letztes Rennen Sieger Dezember 2026', 'Liest im Netz: www.auto-motor-und-sport.de'], Gedächtnis geändert nein, Wörter aus der Antwort im Gedächtnis: keine, Antwort 'Ich schau kurz nach dem letzten Formel-1-Rennen. Die Treffer widersprechen sich ein bisschen, ich öffne eine Seite zur K' |
| Fragen ohne Gedächtnisbezug nicht langsamer | OK | erstes Wort von Claude: mit Übersicht 0.69 s, ohne 0.72 s (Median, je 4 Fragen), Werkzeuge keine |

### Lauf 2026-12-11 03:42, Stufe einzeln (echtes Claude)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 8 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Streich das mit dem Training: ohne 'vergiss' entfernt | OK | vorher in ['ich.md', 'uebersicht.md', 'mika.md'], Eintrag ['- Beintraining mit [[mika]] am 2026-12-13 (Sonntag) (Stand: 2026-12-11)'], Antwort 'Gut, das Training ist gestrichen. ', Training danach noch in keiner Datei |
| Notier dir: landet in den Notizen | OK | Antwort 'Notiert ist gerade noch nicht, ich lege die Idee jetzt ab. ', in den Notizen ['projektideen.md'], im Gedächtnis nichts |

### Lauf 2026-12-11 03:44, Stufe einzeln (echtes Claude)

Einstellungen: Unterbrechen durch Reden an (ab 0.5 s), Folgefrage 8 s, Satzende schlau

| Fall | Ergebnis | Details |
|---|---|---|
| Haiku gibt eine Denkfrage selbst an Sonnet ab | OK | abgegeben ja nach 1.85 s, erster Ton nach 3.56 s, Antwort 'Das Sonnenlicht sieht weiss aus, enthält aber alle Farben. Wenn es in die Atmosphäre trifft, stösst es auf Gasmoleküle. Die streuen das Licht in alle Richtungen' |
