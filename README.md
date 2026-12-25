# Kartenbogen

Lokale Desktop-App für handgemalte Postkarten und Lesezeichen: Scans zuschneiden, Karten mit Labels ordnen und platzsparend auf einem Druckbogen anordnen.

![Karten nach Label, Druckbogen und Einstellungen](doc/bilder/karten-und-bogen.jpg)

**Stand:** Version 0.1, erste Testversion.

## Was die App kann

- PDF- und Bildscans hinzufügen oder in einen Eingangsordner legen, die App liest sie von selbst ein
- Karten im Scan automatisch finden, gerade richten und zuschneiden
- Jeden Zuschnitt von Hand anpassen, mit Vorlagen für die Kartenmasse oder eigenen Massen in cm
- Karten mit einem oder mehreren Labels versehen, einzeln oder viele zugleich
- Gewählte Karten auf A4, A3, SRA3 oder einem eigenen Papierformat anordnen, das Papier wird möglichst voll belegt
- Eckmarken oder gestrichelte Linien zum Schneiden, auf Wunsch mit Beschnitt und Schnittplan
- Druckfertiges PDF in exakter Grösse speichern oder direkt drucken

Alles läuft lokal. Die App braucht kein Internet, und deine Bilder liegen als normale Dateien in einem Ordner deiner Wahl.

## Installation

Die Pakete liegen unter [Releases](https://github.com/JoelLeupp/kartenbogen/releases). Python brauchst du dafür nicht. Ist dort noch nichts zu sehen, starte die App [aus dem Quellcode](#aus-dem-quellcode-starten).

Die Pakete sind nicht kostenpflichtig signiert. Windows und Mac warnen darum beim ersten Start.

### Windows

1. `Kartenbogen-…-Windows-Setup.exe` herunterladen und öffnen.
2. Erscheint «Der Computer wurde durch Windows geschützt», auf «Weitere Informationen» und dann auf «Trotzdem ausführen» klicken.
3. Dem Setup folgen. Administratorrechte sind nicht nötig.

### Mac

Nötig ist macOS 15 oder neuer.

1. Die DMG-Datei herunterladen: `Mac-AppleSilicon` für Macs mit M-Prozessor, `Mac-Intel` für ältere.
2. Öffnen und «Kartenbogen» in den Ordner «Programme» ziehen.
3. Die App einmal starten und die Warnung schliessen.
4. Unter «Systemeinstellungen», «Datenschutz & Sicherheit» auf «Dennoch öffnen» klicken.

### Linux

Nötig ist ein System ab etwa 2022, zum Beispiel Ubuntu 22.04.

1. Die AppImage-Datei herunterladen.
2. In den Eigenschaften der Datei das Ausführen erlauben, oder im Terminal: `chmod +x Kartenbogen-*-Linux.AppImage`
3. Doppelklicken. Meldet das System, dass FUSE fehlt, hilft `./Kartenbogen-*-Linux.AppImage --appimage-extract-and-run`.

## So geht es

1. **Einrichten:** Beim ersten Start wählst du den Ordner für deine Karten.
2. **Scannen:** Mit 300 dpi oder mehr. Lege die Karten mindestens 5 mm vom Rand des Scanners weg. Mit einem dunklen Karton dahinter klappt die Erkennung am besten.
3. **Hinzufügen:** «Scans hinzufügen» anklicken, Dateien ins Fenster ziehen oder in den Ordner `eingang` legen.
4. **Zuschneiden:** Jede gefundene Karte hat einen Rahmen. Du kannst ihn verschieben, an den Ecken ziehen, gerade richten oder löschen. Ein Fragezeichen heisst: bitte prüfen. Passt alles, speicherst du die Karten.
5. **Ordnen:** Karten anklicken und unten Labels vergeben. Mit der Umschalttaste wählst du mehrere auf einmal.
6. **Drucken:** Papier und Schnittzeichen wählen, dann «PDF speichern» oder «Drucken».

![Scan mit Rahmen zuschneiden](doc/bilder/zuschneiden.jpg)

Wichtig beim Drucken: In den Druckeinstellungen «Tatsächliche Grösse» oder «100 %» wählen, nicht «An Seite anpassen». Mit «Massstab 100 mm» druckt die App eine Linie zum Nachmessen.

### Der Kartenordner

```text
Meine Karten/
  library.json      Formate, Labels und Einstellungen
  eingang/          neue Scans hier hineinlegen
  originale/        unveränderte Kopien der Scans
  postkarten/       zugeschnittene Karten: Bild und Angaben
  lesezeichen/
  druckbogen/       fertige PDFs
  papierkorb/       gelöschte Karten
```

Für eine Sicherung genügt es, diesen Ordner zu kopieren.

## Aus dem Quellcode starten

Mit [uv](https://docs.astral.sh/uv/getting-started/installation/) und Git:

```bash
git clone https://github.com/JoelLeupp/kartenbogen.git
cd kartenbogen
uv run kartenbogen
```

Prüfungen: `uv run ruff check . && uv run pytest`

## Dokumentation

- [Umsetzungsplan](doc/PLAN.md)
- [Entscheidungen](doc/ENTSCHEIDUNGEN.md)
- [Design der Oberfläche](doc/DESIGN.md)
- [Entwürfe der Oberfläche](doc/ENTWUERFE.md)

## Lizenz

Der Code steht unter der [MIT-Lizenz](LICENSE). Die Schrift Figtree steht unter der [SIL Open Font License](src/kartenbogen/ui/fonts/OFL.txt). Die Motive in den Entwurfsbildern sind nicht zur Verwendung freigegeben.
