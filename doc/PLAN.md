# Umsetzungsplan kartenbogen

Stand: 25. Dezember 2026

kartenbogen wird ein lokales Desktop-Programm in Python mit deutscher Oberfläche. Es schneidet Scans zu, automatisch oder von Hand, ordnet Karten nach Labels und erzeugt ein druckfertiges PDF im gewählten Papierformat. Die Umsetzung erfolgt in acht Schritten, jeder mit prüfbarem Ergebnis.

## Masse, Annahmen und offene Punkte

**Die Beispielscans ergeben Postkarten mit rund 150 × 100 mm und Lesezeichen mit rund 200 × 55 mm.** Die Rechnung setzt voraus, dass die Scans A4-Seiten mit 300 dpi sind. So viele Karten passen auf einen Bogen:

| Karte | A4 mit 5 mm Rand | A3 mit 5 mm Rand | SRA3 mit 5 mm Rand |
| --- | --- | --- | --- |
| Postkarte 150 × 100 mm | 3 | 6 | 8 |
| Lesezeichen 200 × 55 mm | 5 | 10 | 12 |

Gerechnet ohne Abstand und ohne Beschnitt. SRA3 ist der übergrosse Druckereibogen mit [320 × 450 mm](https://www.papersizes.org/ra-sra-untrimmed.htm).

Auf A3 fehlen für acht Postkarten nur wenige Millimeter. Mit 143 × 100 mm passen acht, dafür fallen 7 mm vom Bild weg.

Vor dem Start zu klären:

- [ ] Stimmen 150 × 100 mm und 200 × 55 mm? Bitte je ein Original nachmessen.
- [x] Stil der Oberfläche: Kräutergarten, siehe [DESIGN.md](DESIGN.md)

Diese Vorgaben und Annahmen gelten:

- Vorgaben sind 150 × 100 mm, A6 und 200 × 55 mm. Alle Masse sind in der App änderbar.
- Ein Scan kann mehrere Karten und ein PDF mehrere Seiten enthalten. Möglich sind PDF, JPG, PNG und TIFF.
- Gescannt wird mit mindestens 300 dpi. Für 150 × 100 mm sind das 1772 × 1181 Pixel.
- Der automatische Zuschnitt ist Vorarbeit. Von Hand zuschneiden geht immer, bei jedem Scan.
- Der Code steht unter der MIT-Lizenz. Deine Bilder kommen nie ins öffentliche Repository.

## So arbeitet man mit der App

1. **Einrichten:** Beim ersten Start den Ordner für die fertigen Karten wählen. Den Eingangsordner legt die App darin an, er lässt sich aber verschieben.
2. **Scannen oder hochladen:** Dateien ins Fenster ziehen, über «Importieren» wählen oder in den Eingangsordner legen.
3. **Zuschneiden:** Die App findet jede Karte, richtet sie gerade und schneidet sie auf das passende Format zu.
4. **Prüfen:** Neue Zuschnitte erscheinen als Rahmen über dem Scan. Man bestätigt sie, korrigiert sie oder setzt selbst einen Rahmen aus einer Formatvorlage.
5. **Ordnen:** Eine oder mehrere Karten markieren und Labels vergeben, zum Beispiel «floral».
6. **Bogen füllen:** Papierformat und Karten auswählen, dann Stückzahl festlegen oder den Bogen automatisch füllen lassen.
7. **Ausgeben:** Vorschau kontrollieren, dann das PDF speichern oder direkt drucken.

### Aufbau der Oberfläche: Werkbank

Alles Wichtige ist in einem Fenster sichtbar. Es hat zwei Ansichten. Für Anordnung und Gestaltung gilt [DESIGN.md](DESIGN.md):

- **Karten und Bogen:** links die Karten nach Label mit Filter und Label-Vergabe, in der Mitte die Vorschau des Bogens, rechts Papier, Schnittzeichen, Rand, Abstand und Stückzahl. Jede Auswahl ändert die Vorschau sofort.
- **Zuschneiden:** links die Scanseiten mit Status, in der Mitte der Scan mit verschiebbaren Rahmen, rechts Formatvorlagen, Masse in cm, Drehen, Geraderichten und Kartenvorschau. Seiten mit unsicheren Rahmen sind als «Zu prüfen» markiert.

Ordner, Formatlisten und Vorgaben stehen in einem Einstellungsdialog. Der Stil heisst «Kräutergarten». Farben, Schrift und Abstände liegen zentral in einer Datei unter `ui/`, damit sich das Styling ohne Umbau ändern lässt.

- **Labels:** Eine Karte kann mehrere Labels haben und erscheint dann in jeder passenden Gruppe. Karten ohne Label stehen unter «Ohne Label».
- **Formate:** Karten und Papier haben je eine Liste mit Vorlagen. Eigene Formate gibt man mit Breite und Höhe in cm ein, mit Komma oder Punkt.
- **Originalscans:** Sie bleiben immer unverändert erhalten. Jeder Zuschnitt lässt sich neu machen.

Nicht in Version 1: Rückseiten, CMYK-Umwandlung, Cloud, Konten und automatische Updates.

## Technik und Dateien

Python passt am besten, weil die Bibliotheken für Bilderkennung, Farbprofile und millimetergenaue PDFs dort ausgereift sind. Die Versionen sind der Stand auf PyPI vom 25. Dezember 2026.

| Aufgabe | Bibliothek | Version |
| --- | --- | --- |
| Fenster und Bedienung | [PySide6](https://pypi.org/project/PySide6/) | 6.12.1 |
| Karten im Scan finden | [opencv-python-headless](https://pypi.org/project/opencv-python-headless/) | 5.1.0.95 |
| Bilder lesen, Farbprofile, Auflösung | [Pillow](https://pypi.org/project/pillow/) | 13.0.0 |
| Bilder aus PDF-Scans holen | pikepdf | 10.19.0 |
| PDF erzeugen | [reportlab](https://pypi.org/project/reportlab/) | 5.2.0 |
| PDF-Seiten darstellen und drucken | [pypdfium2](https://pypi.org/project/pypdfium2/) | 5.16.0 |
| Ordner für Einstellungen finden | [platformdirs](https://pypi.org/project/platformdirs/) | 4.16.0 |
| Dateien prüfen und speichern | [pydantic](https://pypi.org/project/pydantic/) | 2.14.4 |
| Installationspakete bauen | [PyInstaller](https://pypi.org/project/pyinstaller/) | 6.22.3 |

Basis ist Python 3.13, verwaltet mit `uv`. Tests laufen mit `pytest` und `pytest-qt`, die Stilprüfung mit `ruff`.

### Ordner auf dem Computer

Es gibt keine Datenbank. Neben jeder Karte liegt eine kleine JSON-Datei mit gleichem Namen.

```text
Meine Karten/              frei wählbar
  library.json             card formats, paper formats, labels
  eingang/                 watched folder for new scans
  originale/               untouched scans
  postkarten/              cropped cards: .png + .json
  lesezeichen/             cropped cards: .png + .json
  druckbogen/              finished PDFs
  papierkorb/              deleted cards
```

Die JSON-Datei einer Karte enthält:

```json
{
  "schema_version": 1,
  "id": "uuid",
  "title": "Mohnblume",
  "image": "postkarte-1.png",
  "format_id": "postcard-150x100",
  "size_mm": [150, 100],
  "labels": ["floral", "sommer"],
  "source": {"scan_id": "uuid", "file": "scan-001.pdf", "page": 1, "frame_id": "uuid"},
  "dpi": 300,
  "created": "2026-12-25T20:00:00+01:00"
}
```

Die Rahmen eines Scans stehen neben dem Original in `originale/`. So lässt sich jede Karte neu zuschneiden.

### Aufbau des Codes

```text
src/kartenbogen/
  core/       units, formats, models (no Qt imports)
  storage/    library folder, JSON files, inbox
  imaging/    detection, deskew, crop, bleed
  layout/     sheet packing, cut marks
  export/     PDF output
  ui/         windows, German texts
tests/        synthetic scans only
```

### Installation

GitHub Actions baut bei jedem Release drei Pakete: Setup-Datei für Windows, DMG für Mac (Apple Silicon und Intel) und AppImage für Linux. Python muss niemand selbst installieren.

⚠️ Ohne kostenpflichtige Signatur warnen Windows und Mac beim ersten Start. Auf dem Mac gibt man die App unter [«Datenschutz & Sicherheit»](https://support.apple.com/en-euro/102445) einmal frei. Die Anleitung im README zeigt das Schritt für Schritt.

## Automatischer Zuschnitt

**Die App findet alle 38 Karten in den Beispielscans, 36 davon sicher.** Das Verfahren sucht die feine Schattenlinie an der Oberkante, denn das weisse Papier hebt sich sonst kaum vom weissen Scannerdeckel ab. Die zwei unsicheren Karten liegen direkt am Scanrand. Die App schlägt dort aus den Abständen im Stapel einen Rahmen vor und markiert ihn zum Prüfen.

Die Auflösung im PDF ist unzuverlässig: Die Beispiele melden 498 dpi, gemessen passen 300 dpi. Die App vergleicht darum die gefundenen Kantenlängen mit den bekannten Kartenbreiten und lässt die dpi von Hand ändern.

1. Bei PDFs das eingebettete Bild jeder Seite unverändert herauslösen. Bei Bildern die EXIF-Drehung anwenden. Farbprofil übernehmen.
2. Dünne, dunkle, fast waagrechte Linien suchen und Neigungen bis etwa 1° durchprobieren. Für schräg liegende Karten den Bereich erweitern.
3. Nur Linien behalten, die ohne Lücken durchlaufen und höchstens 4 % von einer bekannten Kartenbreite abweichen. Linien im Bild selbst fallen so weg.
4. Den Rahmen des Formats an der Oberkante ansetzen. Die rechte Kante dient als Kontrolle.
5. Kräftig bemalte Karten zusätzlich über ihre Farbfläche suchen (`cv2.minAreaRect`).
6. Gerade drehen, zuschneiden und als PNG speichern. Ein kleiner Einzug von 0,5 mm entfernt die Schattenlinie, einstellbar.
7. Bei Zweifeln nichts raten, sondern unter «Zu prüfen» ablegen. Die äussersten 8 Pixel des Scans ignorieren.

Zwei Tipps in der App verbessern die Erkennung: Karten mindestens 5 mm vom Scanrand weg legen und wenn möglich einen dunklen Karton dahinter.

**Von Hand:** Diese Ansicht steht für jeden Scan bereit, auch nach einem gelungenen automatischen Zuschnitt. Man wählt eine Formatvorlage, und der Rahmen behält deren Seitenverhältnis. Er lässt sich verschieben, vergrössern und drehen, mit Lupe an den Ecken. Jede Karte lässt sich in 90-Grad-Schritten drehen, weil Motive im Scan quer oder kopfüber liegen können, und in Zehntelgrad fein ausrichten. Unter 300 dpi in Druckgrösse zeigt die App eine Warnung.

## Druckbogen

Die App ordnet Karten so an, dass jeder Schnitt gerade durch den Bogen oder ein bereits abgetrenntes Stück läuft. Nur so lässt sich der Bogen mit einer Schneidemaschine zerteilen.

Beispiel A3 quer, 150 × 100 mm, 5 mm Rand: oben vier Karten hochkant (400 × 150 mm), darunter zwei quer (300 × 100 mm). Schnittmarken stehen am Bogenrand auf jeder Schnittkante.

- **Bogen:** A4, A3, SRA3 oder ein eigenes Papierformat, hoch oder quer. Druckerrand, Abstand und Beschnitt sind einstellbar. Vorgabe: A3, 5 mm Rand, 2 mm Abstand.
- **Anordnung:** Die App prüft mehrere Aufteilungen, auch gedreht und gemischt, und nimmt die mit der grössten belegten Fläche.
- **Menge:** Entweder feste Stückzahl pro Karte oder «Bogen füllen», das die gewählten Karten gleichmässig wiederholt. Was nicht passt, kommt auf weitere Bögen.
- **Schnittmarken:** Kurze Striche am Bogenrand zeigen jede durchgehende Schnittkante. Bei Abstand zwischen den Karten kommen Eckmarken dazu. Reicht der Platz für Marken nicht, warnt die App.
- **Gestrichelte Linien:** Zuschaltbar, nur auf der Schnittkante. Ohne Abstand können sie als feine Spur am Kartenrand sichtbar bleiben.
- **Beschnitt:** Zusätzliches Bild über die Schnittkante hinaus, damit kein weisser Rand entsteht. Dafür spiegelt die App den Bildrand, denn neben der Karte zeigt der Scan nur den Scannerdeckel.
- **PDF:** Exakte Grösse 1:1, Bilder ohne sichtbaren Qualitätsverlust, Farben in sRGB. Ein 100-mm-Massstab am Rand ist zuschaltbar.
- **Schnittplan:** Ein zweites PDF nummeriert die Schnitte in der richtigen Reihenfolge.

Für die Druckerei eignet sich SRA3 mit 2 mm Beschnitt: Acht Postkarten mit 150 × 100 mm belegen dann 308 × 416 mm und lassen 6 mm seitlich und 17 mm oben und unten für Marken.

## Umsetzung mit Claude Code

Claude Code arbeitet die Schritte der Reihe nach ab. Ein Schritt ist fertig, wenn seine Prüfung und alle Tests bestehen.

| Schritt | Inhalt | Fertig, wenn | Stand |
| --- | --- | --- | --- |
| 1. Grundgerüst | Projekt mit `uv`, leeres Fenster, `ruff`, `pytest`, Prüfung auf Linux, Windows und Mac | Das Fenster startet, und die Prüfung ist auf allen drei Systemen grün | Erledigt |
| 2. Masse und Dateien | Formate, Umrechnung cm/mm/Pixel, Ordnerstruktur, JSON-Dateien, Einstellungen | Karten überstehen einen Neustart; ein Abbruch beim Speichern beschädigt keine Datei | Erledigt |
| 3. Automatischer Zuschnitt | Erkennung, Geraderichten, Formatabgleich, Bewertung der Sicherheit | Künstliche weisse Karten auf weissem Grund, 1 bis 5 pro Seite, stimmen auf 0,5 mm; in den Beispielscans werden mindestens 36 von 38 Karten erkannt | Erledigt |
| 4. Import und Prüfen | PDF und Bilder per Drag-and-drop, Eingangsordner, Zuschnitt von Hand mit Formatvorlagen | Eine Datei im Eingangsordner erscheint ohne Klick; halb kopierte Dateien werden abgewartet; Doppelte werden erkannt | Erledigt |
| 5. Karten und Labels | Vorschaubilder, Mehrfachauswahl, Labels, Gruppen und Filter | 20 Karten erhalten in einem Schritt ein Label; 500 Karten scrollen flüssig | Erledigt, flüssiges Scrollen mit 500 Karten noch auf einem echten Gerät prüfen |
| 6. Bogen berechnen | Anordnung, Füllen, Stückzahlen, Schnittfolge | Alle Zahlen der Tabelle oben werden ohne Abstand und Beschnitt erreicht; keine Karte überlappt oder liegt im Druckerrand | Erledigt |
| 7. Vorschau und PDF | Vorschau, Schnittmarken, Linien, Beschnitt, Schnittplan | Seite und Karten stimmen im PDF auf 0,1 mm; ein Testdruck wurde nachgemessen | PDF geprüft, Testdruck fehlt noch |
| 8. Pakete und Anleitung | Setup-Datei, DMG, AppImage, deutsches README mit Bildern | Installation und Start klappen auf je einem frischen System | Pakete für Linux, Windows und Apple Silicon gebaut und mit Selbsttest geprüft, Mac mit Intel offen, Test auf echten Geräten fehlt noch |

Die Beispielscans bleiben lokal und ausserhalb des Repositorys. Den Pfad dazu liest der Test aus der Umgebungsvariable `KARTENBOGEN_SAMPLES`; fehlt sie, wird dieser eine Test übersprungen.

Der Versuch zur Kartenerkennung liegt in [`prototypes/detect_cards.py`](../prototypes/detect_cards.py). Er dient als Vorlage für Schritt 3 und ist kein App-Code.
