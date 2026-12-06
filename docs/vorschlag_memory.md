# Gedächtnis von Jarvis (Schritt 8b)

Olivers Entscheidung vom 2026-12-02. Sie ersetzt den Vorschlag vom 2026-12-01 mit Datenbank, lokalem Modell und Wortsuche, der ist verworfen. Gebaut in 6g.

## So ist es gebaut

- **Kein lokales Modell, keine Wortsuche im Jarvis Code.** Claude durchsucht die Dateien selbst, mit Read, Grep und Glob, so gründlich, wie die Frage es braucht.
- **Speicherort:** normale Textdateien, die Oliver auch selbst im Editor ändern kann.
  - `privat\gedaechtnis\`
    - `ich.md`: über Oliver
    - `personen\<name>.md`, `projekte\<name>.md`, dazu weitere Themen nach Bedarf
    - `uebersicht.md`: eine Zeile pro Datei mit dem, was drinsteht. Geht bei jeder Frage unsichtbar mit.
    - `verhalten.md`: Regeln von Oliver für Jarvis selbst ("das solltest du nicht mehr tun"). Geht bei jeder Frage mit.
  - `privat\notizen\`: Sachen zum Aufbewahren, zum Beispiel Ideen und Listen.
  - Die Dateien verweisen aufeinander mit `[[name]]`, für das Netz in Schritt 12.
- **Lesen:**
  - Das antwortende Claude liest nur in diesen zwei Ordnern. Sie sind seine Arbeitsordner.
  - Read, Grep und Glob sind dort ohne Rückfrage erlaubt, alles andere wird abgelehnt. Das gilt auch für den Rest von `D:\Jarvis` und für `privat\persona.md`.
  - Probe 2026-12-02: Steht "Read" pauschal in der Freigabe, darf Claude überall lesen. Darum steht es dort bewusst nicht.
- **Schreiben:**
  - Ein eigener Durchgang mit Sonnet, direkt nach jeder Frage im Hintergrund. Oliver wartet nicht darauf.
  - Er bekommt nur Olivers eigene Worte, dazu die letzten drei Äusserungen für "Vergiss das". Er sieht nie Antworten, Suchergebnisse, Webseiten oder Wetterdaten.
  - Er schreibt nur in den zwei Ordnern.
- **Was gespeichert wird:**
  - "Merk dir …" sofort. Jarvis bestätigt kurz.
  - "Vergiss …" entfernt den Eintrag ganz. Leere Dateien werden gelöscht, ihre Zeile in der Übersicht auch.
  - "Notier dir …" und "Schreib auf …" kommen in die Notizen.
  - Sonst nur, was dauerhaft wichtig ist.
  - Hinweise zum Verhalten kommen in `verhalten.md`.
- **Übersicht:**
  - Der Schreiber führt sie bei jeder Änderung nach.
  - Ändert Oliver eine Datei selbst, merkt Jarvis das am Datum der Datei, beim Start und nach jedem Schreiben, und lässt die Übersicht nachführen.
- **Regel im Systemprompt:** Erinnerungen nur benutzen, wenn sie die Antwort wirklich verbessern. Nicht ungefragt einstreuen, und nicht ansagen, wenn Jarvis kurz nachschaut.
- **Sicherung:** `scripts\sicherung.ps1 <Name>` (robocopy). Sie nimmt `privat\gedaechtnis` und `privat\notizen` mit und bricht ab, wenn die beiden fehlen.

## Gemessen (Ablauftest 2026-12-02, Testordner `data\test_gedaechtnis`)

- "Merk dir, dass mein Lieblingsessen Lasagne ist.": Jarvis bestätigt mit "Okay, merk ich mir.", der Schreiber braucht 6 s im Hintergrund und speichert in `ich.md`.
- In einem neuen Gespräch "Was ist eigentlich mein Lieblingsessen?": Jarvis liest `ich.md` und sagt "Lasagne". Der erste Ton kam nach 3,7 s.
- "Vergiss mein Lieblingsessen.": danach steht es in keiner Datei mehr.
- Fragen ohne Gedächtnisbezug: Das erste Wort von Claude kam mit Übersicht nach 0,89 s, ohne nach 0,86 s. Jarvis schaut dabei nicht nach.
- Nach einer Websuche (Formel 1) wurde nichts gespeichert.
