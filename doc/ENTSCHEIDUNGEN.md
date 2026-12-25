# Entscheidungen

Stand: 25. Dezember 2026. Technische Einzelheiten stehen im [Umsetzungsplan](PLAN.md).

## Vom Auftraggeber festgelegt

| Thema | Entscheidung |
| --- | --- |
| Name | kartenbogen |
| Sprache | Code auf Englisch, App und Beschreibung auf Deutsch |
| Plattformen | Linux, Windows und Mac, einfach zu installieren; dazu eine Version für Android |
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
| Eingangsordner | Alle zwei Sekunden nachsehen statt überwachen | Klappt auch auf Netzlaufwerken; halb kopierte Dateien werden abgewartet |
| Dateien im Eingangsordner | Bleiben liegen, die App kopiert sie nach `originale` | Die App löscht nie einen Scan |
| Gelöschte Karten | Kommen in den Ordner `papierkorb` | Versehen lassen sich rückgängig machen |
| Unsichere Rahmen | Mit Fragezeichen vorschlagen, nie von selbst speichern | Automatik ist nur Vorarbeit |
| Bogen füllen | Zuerst alle gewählten Karten gleich oft, dann möglichst viel Fläche | Sonst würde nur das dichteste Format gedruckt |
| Beschnitt | Bildrand spiegeln | Neben der Karte zeigt der Scan nur den Scannerdeckel |
| Pakete | Setup, DMG und AppImage, ohne Signatur, zuerst als Entwurf eines Releases | Veröffentlicht wird erst nach einem Test |
| Prüfung ohne freien Mac-Rechner | Startet von selbst neu, höchstens viermal | GitHub bricht sie nach 15 Minuten Warten ab, obwohl kein Test gescheitert ist |
| Macs mit Intel-Prozessor | Kein Paket | `pikepdf` gibt es dort nicht fertig, Homebrew unterstützt diese Macs nicht mehr |
| Lizenz | MIT | Einfach und offen |
| Originalkunst | Original-Scans kommen nie ins Repository, nur Entwurfsbilder in Bildschirmauflösung | Das Repository ist öffentlich |

## Handy-Version

| Thema | Entscheidung | Grund |
| --- | --- | --- |
| Aufbau | Eigene App im Ordner `mobile/`: Oberfläche in TypeScript, darum herum eine kleine Android-App in Java | PySide6 ist auf Android schwer zu bauen und nicht für kleine Bildschirme gemacht |
| Bedienung | Werkbank auf drei Bereiche verteilt: Karten, Zuschneiden, Bogen | Vier Spalten haben auf dem Handy keinen Platz |
| Logik | Erkennung, Anordnung und Schnittzeichen aus der Desktop-App übertragen, mit denselben Tests | Beide Versionen sollen gleich arbeiten; Änderungen immer in beiden machen |
| Dateien | Gleicher Aufbau des Kartenordners, im privaten Speicher der App | Eine Sicherung vom Handy lässt sich auf dem Computer öffnen |
| Internet | Die App verlangt keine Berechtigung dafür | Bilder können das Handy nur verlassen, wenn man sie selbst teilt oder speichert |
| Verteilung | APK unter «Releases», nicht im Play Store | Sofort testbar, ohne Entwicklerkonto |
| Signatur | Eigener Schlüssel ausserhalb des Repositorys | Nur damit lassen sich neue Versionen über die alte installieren |

## Noch offen

- Kartenmasse nachmessen: Aus den Scans ergeben sich rund 150 × 100 mm und 200 × 55 mm, falls sie A4 mit 300 dpi sind.
