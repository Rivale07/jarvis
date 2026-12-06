# Vorschlag: Schritt 9, echte App mit Text und Hologramm

Stand 2026-12-03. Noch nichts davon ist gebaut. Oliver entscheidet.

## 1. Technik für die App unter Windows

| Weg | Wie | Platz und Speicher | Für | Gegen |
|---|---|---|---|---|
| **pywebview** (Empfehlung für den Anfang) | Python Paket, öffnet ein echtes Fenster mit Edge WebView2. Das ist in Windows 11 schon drin. Die heutige Oberfläche (HTML/JS über WebSocket) läuft darin weiter | wenige MB im `.venv`, etwa 80 bis 150 MB Arbeitsspeicher | nur Python, kein neues Werkzeug, die Oberfläche bleibt, rahmenlos und "immer oben" geht | durchsichtige Fenster gehen nur eingeschränkt, weniger Feinschliff als Tauri |
| Tauri | Rust plus WebView2, eigenes kleines Programm | App etwa 10 MB, Rust Werkzeuge etwa 2 GB (auf D einrichtbar) | sehr klein und schnell, sauber durchsichtig, eigener Autostart und eigenes Tray | neue Sprache (Rust) und Werkzeugkette, mehr Aufwand |
| Electron | Node.js plus eigener Chromium | App etwa 150 MB, 150 bis 300 MB Arbeitsspeicher | sehr verbreitet, alles in JavaScript | gross und schwer für ein Fenster |
| Qt (PySide6) | native Oberfläche in Python | etwa 300 MB | sehr flexibel | die Oberfläche müsste neu gebaut werden, 3D ist umständlich |

**Empfehlung: pywebview.** Die App ist ein Fenster um die heutige Oberfläche, also kein Neubau. Reicht es später nicht mehr, zum Beispiel für ein ganz durchsichtiges Hologramm über dem Desktop, lässt sich dieselbe Oberfläche in Tauri packen. Die Arbeit an HTML und JavaScript geht dabei nicht verloren.

## 2. Text synchron zum Vorlesen

- Der Vorleser weiss schon heute, wann jeder Satz anfängt und wie lange er dauert, denn der Ton ist fertig erzeugt, bevor er abgespielt wird.
- Neu schickt er beim Start jedes Satzes eine Nachricht `satz` mit dem Text und der Dauer an das Fenster.
- Das Fenster zeigt den Satz Wort für Wort, verteilt über die Dauer. Grundlage ist die Länge der Wörter in Buchstaben. Das ist auf etwa 0,2 s genau, für das Auge reicht das.
- Später ginge es genauer mit den Lautzeiten von Piper, also wann welcher Laut kommt. Das prüfe ich erst, wenn die einfache Lösung nicht reicht.
- Was Claude schon geschrieben hat, aber noch nicht vorgelesen wurde, bleibt unsichtbar. Beim Unterbrechen steht also genau das da, was du gehört hast. Heute wird es nachträglich gekürzt.

## 3. Das Hologramm

- **Three.js (WebGL) im Fenster.** Die Grafikkarte zeichnet es, die RTX 3060 Ti langweilt sich dabei (wenige Prozent).
- Eine eigene Form, zum Beispiel eine Kugel oder ein Ring aus einigen tausend Partikeln, mit Leuchten.
- **Zustände:**
  - wartet: ruhig atmend
  - hört: zieht sich zusammen, grün
  - denkt: dreht sich
  - sucht: Partikel kreisen
  - spricht: schwingt mit der Stimme
  - Sonnet denkt: andere Farbe
- **Mit der Stimme schwingen:** Der Vorleser schickt pro Satz eine grobe Lautstärkekurve (20 Werte pro Sekunde, aus dem fertigen Ton berechnet) mit. Das Hologramm bewegt sich dazu, ohne dass das Fenster selbst Ton bekommt.
- **Klicks, Tastatur und Maus:**
  - Klick: zuhören
  - Maus darüber: Partikel weichen aus
  - Ziehen: drehen
- Three.js liegt lokal im Projekt (etwa 0,6 MB), nicht aus dem Netz geladen.
- Wichtig: ein eigenes Design, keine Nachbildung des Jarvis aus den Filmen.

## 4. Was in einem ersten Schritt sinnvoll ist

1. Die App mit pywebview ersetzt das Browserfenster. Tray, Autostart und Verknüpfung starten die App, das Tray kann das Fenster zeigen und verstecken.
2. Text synchron zum Vorlesen, auf Satz- und Wortebene, wie oben beschrieben.
3. Das Hologramm in einer ersten Fassung: Partikelkugel mit den Zuständen und der Lautstärkekurve, Klick zum Zuhören.

**Später:** Partikel, die auf die Maus reagieren, durchsichtiges Fenster über dem Desktop (dafür eventuell Tauri), Canvas (Schritt 11) und die Dev-Schicht (Schritt 12).

## 5. Was es kostet

- **Aufwand:** etwa zwei Runden wie 6g, also eine für Fenster und Text, eine für das Hologramm. Dazu kommen Feinheiten nach deinem Test.
- **Platz:** pywebview wenige MB, Three.js 0,6 MB. Es kommt kein neues Modell dazu.
- **Arbeitsspeicher:** etwa 100 bis 200 MB mehr als heute mit dem Browserfenster.
- **Tempo:** Auf die Antwortzeit hat das keinen Einfluss. Die neuen Nachrichten sind klein, das Hologramm läuft auf der Grafikkarte neben Whisper. Ich messe nach, ob Whisper dadurch langsamer wird.
- **Abo-Limit:** kein Einfluss.

## 6. Was du entscheiden oder liefern musst

1. **Aussehen des Hologramms:**
   - Form: Kugel, Ring, Gesicht, Wellenform oder etwas anderes?
   - Farben und Stil, gern als Bilder oder Skizzen, die dir gefallen
2. **Fenster:**
   - normales Fenster oder rahmenlos?
   - "immer oben" ja oder nein?
   - Grösse und Ort
   - Soll es sich nach einer Antwort von selbst verkleinern?
3. **Text:** Wort für Wort oder Satz für Satz? Wie viel alter Verlauf bleibt sichtbar?
4. **Technik:** einverstanden mit pywebview, oder lieber gleich Tauri (mehr Aufwand, dafür sauber durchsichtig)?
5. **Tastenkürzel** zum Zeigen und Verstecken der App, zum Beispiel Strg+Alt+Leertaste.
