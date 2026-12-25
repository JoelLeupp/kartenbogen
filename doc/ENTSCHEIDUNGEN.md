# Entscheidungen

Stand: 25. Dezember 2026. Technische Einzelheiten stehen im [Umsetzungsplan](PLAN.md).

## Vom Auftraggeber festgelegt

| Thema | Entscheidung |
| --- | --- |
| Name | kartenbogen |
| Sprache | Code auf Englisch, App und Beschreibung auf Deutsch |
| Plattformen | Linux, Windows und Mac, einfach zu installieren |
| Betrieb | Vorerst nur lokal, alles in Dateien, Speicherordner frei wählbar |
| Kartenmasse | Format wählen oder Masse in cm eingeben |
| Papier | Papierformat frei wählbar, zum Beispiel A4 oder A3 |
| Zuschnitt | Automatik als Vorarbeit, Zuschnitt von Hand mit Formatvorlagen jederzeit möglich |
| Import | Scans hochladen oder in einen Ordner legen |
| Labels | Mehrere pro Karte, einzeln oder für mehrere Karten zugleich vergeben, Ansicht nach Label |
| Druckbogen | Eine oder mehrere Karten, Papier möglichst voll belegt, klare Schnittzeichen |
| Layout | Werkbank: Karten, Bogen und Einstellungen in einem Fenster |
| Stil | Kräutergarten, siehe [DESIGN.md](DESIGN.md) |

## Technisch gewählt

| Thema | Entscheidung | Grund |
| --- | --- | --- |
| Programmiersprache | Python 3.13 | Ausgereifte Bibliotheken für Bilderkennung und millimetergenaue PDFs |
| Oberfläche | PySide6 | Ein Programm für alle drei Systeme, ohne Browser |
| Datenhaltung | PNG plus JSON-Datei pro Karte | Lesbar, leicht zu sichern, keine Datenbank |
| Kartenerkennung | Schattenlinie an der Oberkante suchen | Weisse Karten auf weissem Grund; im Versuch 36 von 38 erkannt |
| Anordnung | Nur durchgehende Schnitte (Guillotine-Prinzip) | Bogen lässt sich mit der Schneidemaschine zerteilen |
| Lizenz | MIT | Einfach und offen |
| Originalkunst | Original-Scans kommen nie ins Repository, nur Entwurfsbilder in Bildschirmauflösung | Das Repository ist öffentlich |

## Noch offen

- Kartenmasse nachmessen: Aus den Scans ergeben sich rund 150 × 100 mm und 200 × 55 mm, falls sie A4 mit 300 dpi sind.
