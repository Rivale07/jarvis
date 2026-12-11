# Konzept: die App von Jarvis

Stand 2026-12-10 (Runde 9b). Alle Interface Ideen von Oliver, jeweils mit dem Schritt, in den sie gehören.
Gebaut wird nur, was im aktuellen Schritt steht. Das Hologramm ist `docs/design/hologramm_vorlage.html`
(Olivers fertiger Favorit), es wird 1:1 übernommen.

## Schritt 9 (jetzt): die App

**Hülle und Fenster**
- Die heutige Oberfläche läuft in einer echten App, der Browser fällt weg. Nichts geht verloren: Mikro Anzeige,
  Gehirn Schild, Zeiten, Ereignisse, Tippen, Leertaste zum Zuhören.
- Zwei Ansichten, beide rahmenlos, Grösse und Ort werden gemerkt, ein Knopf wechselt:
  - grosse Ansicht als echtes Fenster (9b): öffnet maximiert (Taskleiste bleibt frei), drei Fensterknöpfe im
    Stil der App, Doppelklick auf den Kopf maximiert, Snap und Win+Pfeile, Grösse an allen Rändern. X versteckt
    nur ins Tray, Beenden über Tray und Rechtsklick
  - kompakte Leiste (immer oben, verschiebbar, schmal mit Mindest- und Höchsthöhe, Pegel nur beim Zuhören)
- Autostart wie bisher, standardmässig nur im Tray (einstellbar). Klick aufs Tray oder Win+Shift+J zeigt und
  versteckt die App. Strg+Alt+J zum Zuhören bleibt. Kein Doppelstart, keine Desktop Verknüpfung.

**Grosse Ansicht** (9b)
- Hologramm gross in der Mitte, etwa halbe Fensterhöhe. Darunter Du Zeile und Antwort, mittig, oben und unten
  weich ausgeblendet. Rechts bleibt Platz für die Canvas (Schritt 11).
- Zustand klein oben links (Erklärung im Tooltip). Kopf mit Symbolknöpfen: Mikro stumm, Leiste, Log, Einstellungen.
- Unter jeder Antwort klein: Gehirn, Zeiten, "Gemerkt: Datei" (Klick zeigt vorher und nachher, Rückgängig),
  Quellen der Websuche (klickbar), Kopieren. Werkzeug Chips über der Antwort. Mikro und Ereignisse im Log.
- Unten die Texteingabe mit der Modellwahl.
- Limit und abgelaufene Anmeldung als Band oben (wann frei, oder was zu tun ist).

**Text**
- Gesprochene Antworten erscheinen Wort für Wort, genau dann, wenn die Stimme das Wort sagt. Look wie in der
  Vorlage (Wörter blenden mit leichter Unschärfe ein).
- Im Text steht immer das Originalwort ("Huffman"), auch wenn die Stimme die Aussprache aus dem Wörterbuch nimmt.
- Ältere Sätze werden blasser.
- Unterbrochen: nur, was wirklich gesprochen wurde, bis zum letzten gehörten Wort, dazu klein "abgebrochen".
  Ein Klick zeigt den Rest.
- Getippt heisst leise: Getippte Fragen beantwortet Jarvis nur als Text, direkt und lesbar formatiert
  (Absätze, Listen, Code), ohne Stimme und ohne Folgefragen Zuhören. Schalter neben der Eingabe, Standard leise.

**Modellwahl bei der Texteingabe**
- Auto, Haiku, Sonnet, Opus. Gilt nur für Getipptes, bleibt, bis Oliver umstellt, immer sichtbar.
  Gesprochenes läuft immer auf Auto.
- Auto: heutiges Verhalten (Haiku gibt selbst an Sonnet ab, offene Sonnet-Antwort geht an Sonnet).
  Haiku: antwortet selbst, ohne Abgabe. Sonnet: direkt. Opus: drittes Gehirn, nur wenn gewählt, nicht aufgewärmt.
- Das Gehirn Schild zeigt immer, wer wirklich geantwortet hat.

**Kompakte Leiste**: ohne Hologramm. Zustand, Du Zeile, aktueller Satz, Mikro stumm, Knopf zur grossen Ansicht.

**Mikro stumm**: das bestehende Pausieren aus dem Tray, als gut sichtbarer Knopf in beiden Ansichten.

**Zustände und Ereignisse**: Die App rät nie, sie zeigt nur, was das Backend schickt (Zustand, Wort Zeiten,
Pegel vom Mikro und von der Stimme).

**Hologramm** (aus der Vorlage, Choreografie "Welle" auf dem Thomas Attraktor)
- Ohne Demo Antworten, Demo und Tour Knöpfe, "Echtes Mikro", Infotext und Tasten 1 bis 5.
- Ziehen dreht die Form, sie dreht sich nicht von selbst. Tippen bringt die Funken in Bewegung.
- wartet = Ruhe, hoert und folgefrage = Hört zu (echter Mikro Pegel), erkennt und denkt = Denkt,
  spricht = Spricht (Welle bei jedem echten Wort), unterbrochen = kurz Hört zu, kein_mikro = Kein Mikro.
- sucht = "Scanner", pausiert = "Gedimmt" (Olivers Wahl nach 9a).
- Vorschau in den Einstellungen (Kategorie Hologramm): alle Zustände zum Durchklicken.

**Bedienung**: Klick aufs Hologramm startet das Zuhören, während Jarvis spricht heisst Klick Stopp.
Leertaste wie bisher, Esc ist immer Stopp. Rechtsklick: Ansicht wechseln, Mikro stumm, Einstellungen,
Protokoll live, Beenden.

**Einstellungen** (eigene Datei, `config.py` liefert nur die Standardwerte). Seit 9b eine ganze Seite mit
Seitenleiste: App, Jarvis, Hologramm, Persona und Gedächtnis, Log, später die Dev Schicht als eigene Kategorie.
Esc schliesst, die Knöpfe im Kopf springen zur passenden Kategorie. Design: `docs/design.md`.
- App: Startansicht, Leiste immer oben, Getippt heisst leise als Standard, Schriftgrösse, Tastenkürzel.
- Hologramm: an oder aus, Bilder pro Sekunde (auch "wie der Bildschirm"), Vorschau.
- Log: Ereignisse mit Zeit, Mikro, Knopf "Protokoll live".
- Jarvis: Wake Word, Folgefragen Fenster, Standard Modell für Getipptes, Tempo und Lautstärke der Stimme,
  Autostart, Tage für Protokolle (mindestens 90).
- Persona und Gedächtnis: einfacher Texteditor für `privat/persona.md`, `privat/gedaechtnis/`, `privat/notizen/`.
  Speichern gesperrt, solange der Schreiber läuft. Eine geänderte Persona wirkt im nächsten ruhigen Moment.

**Grafikkarte**: gleiche Bildrate in Ruhe und Bewegung. Gezeichnet wird nicht, wenn versteckt, minimiert, ganz
verdeckt, in der Leiste, bei offener Einstellungsseite oder wenn ein fremdes Programm (Spiel) die Grafikkarte braucht.

## Schritt 10: Werkzeuge

- Timer, Wecker und Erinnerungen, als Windows Benachrichtigung.
- Die App per Sprache steuern (Ansicht wechseln, Einstellungen, Mikro stumm).
- Anruf Modus: ein längeres Gespräch ohne Wake Word.
- Output Ordner mit Unterordnern, in dem Jarvis alles darf (nicht im Repo).
- Opus Hintergrundaufträge mit Fortschritt und Meldung, wenn fertig.
- Geöffnete Dateien und Webseiten als Quellen anzeigen.
- Freigabe Fenster: Jarvis fragt, bevor er ausserhalb vom Output Ordner etwas macht.
- Not Aus Knopf, der alles stoppt.
- Bildschirm sehen, Maus und Tastatur steuern, mit sichtbarer Anzeige in der kompakten Leiste, was er gerade tut.
- Dateien, Bilder und Screenshots ins Fenster ziehen, Zwischenablage als Input.

## Schritt 11: Canvas

- Jarvis zeigt selbst etwas an, wenn die Antwort etwas zum Anschauen hat, das Hologramm rutscht zur Seite.
- Karten und Routen mit eigenem Design (MapLibre mit OpenStreetMap).
- Bilder und Videos mit Quelle.
- News Zusammenfassungen.
- Diagramme (zum Beispiel Schulnoten).
- Canvas auf dem zweiten Bildschirm.

## Schritt 12: Dev Schicht (Einstieg über die Einstellungen der App)

- Gedächtnis als Netz mit Verknüpfungen.
- Suche, die die Erinnerung mit Animation rausholt.
- Bearbeiten per Sprache.
- Aussprache Wörterbuch bearbeiten.
- Ordnerzugriff (was lesen, was schreiben).
- Output Ordner durchschauen.
- Logs und Zeiten anschauen.
- Verlauf auch von älteren Tagen durchsuchbar.
- Text kopieren oder als Datei in den Output Ordner.

## Schritt 13: Handy

- Dieselbe Oberfläche aufs Handy.

## Verworfen (nicht bauen, auch nicht später)

- Hologramm als Menü für die Dev Schicht (Schwarm teilt sich beim Klick in Bereiche).
- Hologramm in der Ecke oder in der kompakten Leiste.
- Hover Effekte am Hologramm.
- Eigene Farben pro Zustand. Alles bleibt hellblau, auch Kein Mikro.
- Hologramm dreht sich von selbst.
- Andere Formen oder Materialien als die Vorlage.
- Nachbau des Hologramms mit Three.js.
- Startbildschirm mit Uhr und Wetter.
- Weniger Bilder pro Sekunde in Ruhe (ruckelte sichtbar, 9b).
