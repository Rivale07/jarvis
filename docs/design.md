# Design der Jarvis App

Gilt für alles in `ui/`. Vorlage für Farben und Stimmung: `docs/design/hologramm_vorlage.html`.
Die Werte stehen als Variablen oben in `ui/style.css`. Im übrigen CSS kommen nur diese Variablen vor, keine festen Zahlen und keine eigenen Farben.

## Grundsatz
- Ruhig und dunkel, das Hologramm ist das Einzige, was leuchtet. Akzent ist die Farbe des Hologramms (`--c`, `--ca`, `--cb`); sie wechselt mit dem Zustand.
- Wenig Text auf dem Bildschirm. Hinweise stehen im Tooltip (`data-tipp`), nicht dauerhaft daneben.
- Knöpfe im Kopf und in der Leiste sind Symbole mit Tooltip. Textknöpfe gibt es nur in Dialogen und Einstellungen.

## Regel ohne Ausnahme
In jeder Ansicht, bei jeder Fenstergrösse ab der kleinsten und jeder Schriftgrösse von 80 bis 150 %:
- kein Überlauf: kein Inhalt ist grösser als seine Box (ausser in Bereichen, die sichtbar scrollen)
- nichts ist abgeschnitten, nichts liegt ausserhalb des Fensters
- nichts überdeckt etwas anderes (ausser Menüs, Tooltips und Dialoge, die bewusst darüber liegen)
- nichts scheint durch: Menüs, Dialoge, Band und Einstellungsseite sind undurchsichtig
- kein Knopf bricht um: Knopftext steht auf einer Zeile (`white-space: nowrap`), fehlt der Platz, wird die Zeile darum herum umgebrochen, nicht der Knopf

Geprüft wird das automatisch mit `scripts/ansicht_test.py` (Stufe A des Ablauftests, Fall `ansichten`). Die Prüfung selbst steht in `ui/app.js` (`App.pruefen`).

## Werte (Variablen)
| Gruppe | Variablen | Zweck |
|---|---|---|
| Farben | `--grund`, `--flaeche`, `--flaeche-2`, `--feld` | Hintergrund, undurchsichtige Flächen, Eingabefelder |
| Text | `--text`, `--text-hell`, `--text-leise`, `--platzhalter` | normal, Antworten, Nebensache, Platzhalter |
| Signal | `--gut`, `--warn`, `--fehler`, `--rot`, `--rot-grund` | Erfolg, Warnung (Limit), Fehler, Mikro stumm |
| Vergleich | `--neu-grund`, `--weg-grund` | Gedächtnis vorher/nachher |
| Schrift | `--s-xs` … `--s-titel` | alle Grössen, mal `--schrift` (Einstellung) |
| Abstände | `--a1` 4 bis `--a6` 32 px | nur diese sechs |
| Ecken | `--e-s`, `--e-m`, `--e-l`, `--e-rund` | 6, 8, 12 px, Pille |
| Masse | `--kopf`, `--fuss`, `--knopf`, `--symbol`, `--spalte`, `--seitenleiste` | feste Höhen und Breiten |

## Eigene Bedienelemente
Keine Bedienelemente des Browsers (sie sehen in WebView2 nach Windows 7 aus):
- **Schalter** statt Häkchen
- **Regler mit Zahl**: Regler und Zahlenfeld sind gekoppelt, mit Einheit
- **Auswahl**: eigenes Klappmenü (`.auswahl`), mit Tastatur bedienbar
- **Tastenkürzel aufnehmen**: Feld anklicken, Tasten drücken, Esc bricht ab
- **Scrollbalken**: schmal, ohne Pfeile, in Akzentfarbe

## Aufbau der grossen Ansicht
- Kopf (`--kopf`): Zustand klein links, Symbolknöpfe, Fensterknöpfe rechts. Ganzer Kopf zieht das Fenster, Doppelklick maximiert.
- Bühne: Hologramm mittig, etwa halbe Fensterhöhe. Darunter das Gespräch in einer Spalte (`--spalte`), mittig, oben und unten weich ausgeblendet.
- Pro Paar: Du-Zeile, Chips (Werkzeuge), Antwort, darunter klein Gehirn, Zeiten, Gemerkt, Quellen, Kopieren.
- Rechts neben der Bühne bleibt Platz für die Canvas aus Schritt 11 (`#canvas-platz`).
- Fuss (`--fuss`): Modellwahl, Eingabe, Leise.

## Leiste
Schmal, eine bis zwei Zeilen. Der Pegel ist nur beim Zuhören sichtbar. Wächst bis zur Höchsthöhe, wenn die Schrift grösser ist.

## Einstellungen
Ganze Seite, undurchsichtig, mit Seitenleiste. Kopf: Zurück, Titel und Fensterknöpfe auf einer Linie. Esc schliesst. Solange die Seite offen ist, zeichnet die grosse Ansicht nicht.
