# Design: Werkbank im Stil «Kräutergarten»

Entschieden am 25.12.2026. Aufbau: Werkbank, also alles in einem Fenster. Stil: ruhig und natürlich, mit Waldgrün, weichen Ecken und Gelb als Akzent.

Bilder aller Entwürfe: [ENTWUERFE.md](ENTWUERFE.md).

Die Masse stammen aus dem Entwurf mit 1280 × 800 px. Sie sind Richtwerte in logischen Pixeln.

## Farben

| Name | Wert | Verwendung |
|---|---|---|
| `primary` | `#24472F` | Seitenleiste, gewählte Option, Schieberegler |
| `primary-light` | `#3A6246` | Gewähltes Label und gewählter Scan in der Seitenleiste |
| `accent` | `#F2C14E` | Aktiver Bereich in der Navigation, Hauptaktion («PDF speichern», «Karten speichern») |
| `selection` | `#C85F12` | Rahmen und Häkchen gewählter Karten, Zuschnittrahmen |
| `text` | `#1F2E23` | Text auf hellem Grund und auf Gelb |
| `text-on-dark` | `#FFFFFF` | Text auf Waldgrün |
| `text-on-dark-muted` | `#C6D8C4` | Zwischentitel in der Seitenleiste |
| `background` | `#EEF3E6` | Kartenbereich, Zuschneidebereich |
| `background-sheet` | `#DCE7CF` | Fläche hinter dem Druckbogen |
| `surface` | `#FFFFFF` | Einstellungen, Label-Feld, Knöpfe |
| `chip` | `#E4ECD9` | Labels zum Vergeben |
| `border` | `#C9D6BE` | Rand von Knöpfen und Feldern |
| `border-on-dark` | `#9DB79F` | Rand des Knopfs «Scans hinzufügen» |
| `track` | `#D3DDC9` | Schiene der Schieberegler |
| `scan-dim` | `rgba(31, 46, 35, 0.55)` | Abdunkelung ausserhalb des Zuschnittrahmens |

Auf Gelb steht immer dunkler Text, nie weisser. Gelb ist der Hauptaktion und der aktiven Navigation vorbehalten.

## Schrift

Figtree (SIL Open Font License), mit der App ausgeliefert, damit sie auf Linux, Windows und Mac gleich aussieht. Ersatz: Systemschrift.

| Verwendung | Grösse | Gewicht |
|---|---|---|
| App-Name | 23 px | 800 |
| Titel (Label-Gruppe, «Format wählen») | 20 px | 800 |
| Hauptaktion, Angabe unter dem Bogen | 16 px | 700 |
| Abschnittstitel in den Einstellungen | 15 px | 800 |
| Knöpfe, Navigation | 15 px | 700 |
| Labels | 15 px | 600 |
| Fliesstext | 15 px | 400 |
| Angaben zu Scans | 14 px | 400 |

## Formen und Abstände

- Eckenradius: Knöpfe, Felder und Navigation 12 px, Label-Einträge und Chips 10 px, Label-Feld 16 px, Kartenbild 4 px. Der Druckbogen hat keine runden Ecken.
- Höhen: Knöpfe 44 px, Formatvorlagen 48 px, Hauptaktion 50 px.
- Innenabstände: Seitenleiste 14 px, Einstellungen 18 px, Kartenbereich 20 px.
- Zwischen Karten 16 px, zwischen Abschnitten der Einstellungen 22 px, innerhalb eines Abschnitts 8 bis 10 px.
- Schatten nur bei Karten, Label-Feld und Druckbogen, weich und in der Textfarbe mit 12 bis 22 % Deckkraft.
- Gewählte Karte: 3 px Abstand, dann 3 px Rahmen in `selection`, dazu ein rundes Häkchen (24 px) an der oberen rechten Ecke.
- Kartenbilder stehen im selben Massstab zueinander. Ein Lesezeichen ist also auch in der Übersicht schmaler und höher als eine Postkarte.

## Bildschirm 1: Karten und Bogen

Vier Spalten von links nach rechts:

1. **Seitenleiste** (206 px, Waldgrün): App-Name, Navigation («Karten und Bogen», «Zuschneiden»), Labels mit Anzahl (zuerst «Alle», zuletzt «Ohne Label»), unten «Scans hinzufügen».
2. **Karten** (398 px): nach Label gruppiert. Eine Karte mit mehreren Labels erscheint in jeder dieser Gruppen. Ein Klick wählt sie an oder ab, und der Bogen füllt sich sofort neu. Sobald etwas gewählt ist, erscheint unten das Label-Feld, das der ganzen Auswahl ein Label gibt oder ein neues anlegt.
3. **Druckbogen** (restliche Breite): Vorschau im richtigen Seitenverhältnis mit Schnittzeichen. Darunter Anzahl, Papier und belegte Fläche.
4. **Einstellungen** (236 px, weiss):
   - Papier: A4, A3, SRA3 oder eigene Masse in cm, hoch oder quer.
   - Schnittzeichen: Eckmarken oder gestrichelte Linie.
   - Rand (Vorgabe 5 mm) und Abstand der Karten (Vorgabe 2 mm).
   - Auf dem Bogen: gewählte Karten mit Anzahl.
   - «Drucken» und «PDF speichern».

Passen nicht alle gewählten Karten auf den Bogen, sagt die App, wie viele auf einen weiteren Bogen kommen.

## Bildschirm 2: Zuschneiden

1. **Seitenleiste:** wie oben, statt der Labels die neuen Scans mit kleinem Bild, Seite und Anzahl erkannter Karten. Unsichere Scans tragen den Hinweis «prüfen».
2. **Scan** (Mitte): Rahmen auf dem Scan, nummeriert. Der gewählte Rahmen ist durchgezogen und der Rest abgedunkelt, die anderen sind gestrichelt. Rahmen lassen sich verschieben, hinzufügen und löschen.
3. **Format** (290 px, weiss):
   - Vorlagen: Postkarte 15 × 10 cm, Postkarte A6 14,8 × 10,5 cm, Lesezeichen 20 × 5,5 cm, eigene Masse in cm. Hoch oder quer.
   - «Gerade richten» in Zehntelgrad und «Bild drehen» in Schritten von 90°.
   - Vorschau der fertigen Karte.
   - «Karten speichern».

Die automatische Erkennung schlägt nur Rahmen vor. Zuschneiden von Hand ist immer möglich.

## Regeln für die Umsetzung

- Farben, Radien und Abstände einmal zentral festlegen und überall von dort beziehen.
- Text braucht mindestens einen Kontrast von 4,5 : 1.
- Jeder Knopf braucht einen sichtbaren Tastaturfokus: 3 px Rahmen mit 2 px Abstand, in `selection`, auf Waldgrün in `accent`.
- Auswahl nie nur über Farbe zeigen, darum das Häkchen und der durchgezogene Rahmen.
- Bei schmalerem Fenster schrumpft zuerst die Bogenfläche. Der Kartenbereich und die Einstellungen scrollen.
- Ganzzahlige und Komma-Eingaben akzeptieren («9,5» und «9.5»).

## Noch nicht gestaltet

- Leerer Start ohne Karten.
- Auswahl des Scan-Ordners und des Speicherordners.
- Fehlermeldungen, Fortschritt beim Einlesen und Druckdialog.
- Mehrere Bogen nacheinander.

Diese Teile folgen denselben Farben, Schriften und Formen.
