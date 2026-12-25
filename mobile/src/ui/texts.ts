/** All German texts of the app, in Swiss spelling. */

import { findFormat, PAPER_FORMATS } from "../core/formats";
import type { ScanPage } from "../core/models";
import { formatCm, formatNumber, formatSizeCm } from "../core/units";
import type { Cut } from "../layout/pack";

export const T = {
  appName: "Kartenbogen",
  navCards: "Karten",
  navCrop: "Zuschneiden",
  navSheet: "Bogen",
  back: "Zurück",
  close: "Schliessen",
  cancel: "Abbrechen",
  save: "Speichern",
  apply: "Übernehmen",
  more: "Mehr",

  addScans: "Scans hinzufügen",
  all: "Alle",
  withoutLabel: "Ohne Label",
  selectAll: "Alle wählen",
  selectNone: "Keine wählen",
  clearSelection: "Auswahl aufheben",
  noCardsTitle: "Hier erscheinen deine Karten",
  noCards:
    "Füge einen Scan als PDF oder Bild hinzu. Die App findet die Karten darauf und schneidet sie zu.",
  noCardsWithLabel: "Noch keine Karte hat dieses Label.",
  labels: "Labels",
  newLabel: "+ Neu",
  newLabelTitle: "Neues Label",
  newLabelHint: "zum Beispiel floral",
  editLabel: "Label bearbeiten",
  deleteLabel: "Label löschen",
  details: "Bearbeiten",
  cardName: "Name der Karte",
  turnLeft: "Nach links drehen",
  turnRight: "Nach rechts drehen",
  cropAgain: "Neu zuschneiden",
  shareCard: "Bild teilen",
  delete: "Löschen",
  onSheet: "Auf den Bogen",

  noSheetTitle: "Noch nichts auf dem Bogen",
  noSheet: "Wähle unter «Karten» eine oder mehrere aus. Der Bogen füllt sich dann von selbst.",
  chooseCards: "Karten wählen",
  paper: "Papier",
  portrait: "Hoch",
  landscape: "Quer",
  marks: "Schnittzeichen",
  marksCorners: "Eckmarken",
  marksDashed: "Gestrichelte Linie",
  margin: "Rand",
  gap: "Abstand",
  bleed: "Beschnitt",
  bleedHint: "Das Bild läuft über die Schnittkante hinaus. So bleibt kein weisser Rand.",
  cardsOnSheet: "Auf dem Bogen",
  fillSheet: "Bogen füllen",
  scaleBar: "Massstab 100 mm zum Nachmessen",
  cutPlan: "Schnittplan mit nummerierten Schnitten",
  output: "Ausgabe",
  savePdf: "PDF speichern",
  sharePdf: "PDF teilen",
  print: "Drucken",
  savePlan: "Schnittplan speichern",
  noRoomForMarks: "Für die Schnittzeichen ist kaum Platz. Wähle mehr Rand.",
  workingPdf: "Das PDF wird erstellt …",
  printHint: "Beim Drucken «Tatsächliche Grösse» oder «100 %» wählen.",
  fewer: "Weniger",
  another: "Mehr davon",
  width: "Breite in cm",
  height: "Höhe in cm",
  sizeError: "Bitte gib Masse zwischen 1 und 200 cm ein.",

  newScans: "Neue Scans",
  doneScans: "Fertig",
  noScansTitle: "Noch keine Scans",
  noScans:
    "Lege die Karten beim Scannen mindestens 5 mm vom Rand weg. Mit einem dunklen Karton dahinter klappt die Erkennung am besten.",
  loading: "Der Scan wird geladen …",
  saving: "Karten werden gespeichert …",
  turning: "Karten werden gedreht …",
  format: "Format",
  customSize: "Eigene Masse",
  customFormat: "Eigenes Format",
  straighten: "Gerade richten",
  turnImage: "Bild drehen",
  addFrame: "Rahmen hinzufügen",
  removeFrame: "Rahmen löschen",
  detectAgain: "Neu erkennen",
  preview: "So wird die Karte",
  noFrame: "Tippe auf einen Rahmen oder füge einen hinzu.",
  confirmFrame: "Passt so",
  uncertain: "Hier ist die App nicht sicher. Stimmt der Rahmen?",
  editorHint: "Mit einem Finger verschieben, an den Ecken ziehen, mit zwei Fingern zoomen.",

  backup: "Alles sichern",
  backupHint:
    "Speichert alle Karten und Scans als ZIP-Datei. Entpackt lässt sie sich auf dem Computer mit Kartenbogen öffnen. Beim Deinstallieren der App werden die Karten auf dem Handy gelöscht.",
  error: "Das hat nicht geklappt",
  startError: "Der Kartenordner kann nicht gelesen werden.",
} as const;

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;
export const cards = (count: number) => plural(count, "Karte", "Karten");
export const selected = (count: number) => `${cards(count)} gewählt`;
export const saveCards = (count: number) =>
  count ? `${cards(count)} speichern` : "Karten speichern";
export const cardsSaved = (count: number) => `${cards(count)} gespeichert.`;
export const saveCertain = (pages: number) =>
  `${plural(pages, "sichere Seite", "sichere Seiten")} speichern`;
export const deleteCards = (count: number) =>
  `${count === 1 ? "Diese Karte" : `Diese ${count} Karten`} löschen? Der Scan bleibt erhalten, du kannst sie neu zuschneiden.`;
export const deleteLabel = (name: string, count: number) =>
  `Das Label «${name}» löschen? Die ${cards(count)} damit bleiben erhalten.`;
export const pageName = (page: ScanPage) => `Seite ${page.index + 1}`;
export const pageStatus = (page: ScanPage) => {
  const doubtful = page.frames.filter((frame) => !frame.certain).length;
  if (!page.frames.length) return "Bitte prüfen";
  return doubtful ? `${doubtful} Rahmen prüfen` : cards(page.frames.length);
};
export const importing = (index: number, total: number) =>
  total > 1 ? `Lese Scan ${index} von ${total} …` : "Lese den Scan …";
export const importResult = (pages: number, known: number, failed: string[]) => {
  const verb = (count: number) => (count === 1 ? "ist" : "sind");
  const parts: string[] = [];
  if (pages) parts.push(`${plural(pages, "Seite", "Seiten")} ${verb(pages)} bereit zum Zuschneiden.`);
  if (known) parts.push(`${plural(known, "Scan", "Scans")} ${verb(known)} schon vorhanden.`);
  if (failed.length) parts.push(`Nicht lesbar: ${failed.join(", ")}`);
  return parts.join(" ");
};
export const savingPage = (index: number, total: number) => `Speichere Seite ${index} von ${total} …`;
export const unreadable = (count: number) =>
  `${plural(count, "Datei", "Dateien")} im Kartenordner ${count === 1 ? "konnte" : "konnten"} nicht gelesen werden.`;
export const lowResolution = (dpi: number) =>
  `Nur ${Math.round(dpi)} dpi, im Druck eventuell unscharf.`;

export const millimetres = (value: number) => `${formatNumber(value, 1)} mm`;
export const degrees = (value: number) => `${formatNumber(value, 1)}°`;
export const paperName = (width: number, height: number) =>
  findFormat(PAPER_FORMATS, width, height)?.name ?? formatSizeCm(width, height);
export const sheetInfo = (count: number, paper: string, share: number) =>
  `${cards(count)} auf ${paper}, ${Math.round(share * 100)} % belegt`;
export const sheetNumber = (index: number, total: number) => `Bogen ${index} von ${total}`;
export const tooLarge = (titles: string[]) =>
  `${titles.map((title) => `«${title}»`).join(", ")} ${titles.length === 1 ? "ist" : "sind"} zu gross für dieses Papier.`;
export const sheetFileName = (paper: string, date: string) =>
  `Kartenbogen ${paper.replace(" × ", "x")} ${date}`;
export const planFileName = (name: string) => `${name} Schnittplan`;
export const backupFileName = (date: string) => `Kartenbogen Sicherung ${date}.zip`;
export const saved = (name: string) => `«${name}» gespeichert.`;

export const cutPlanTexts = {
  title: "Schnittplan",
  page: (index: number, total: number) =>
    total === 1 ? "Schnittplan" : `Schnittplan, Bogen ${index} von ${total}`,
  cut: (index: number, cut: Cut) =>
    `${index}. ${formatCm(Math.round(cut.position * 10) / 10)} cm von ${cut.vertical ? "links" : "oben"}`,
};
