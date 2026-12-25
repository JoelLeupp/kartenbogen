"""All German texts of the app, in Swiss spelling."""

from kartenbogen.core.formats import paper_for_size
from kartenbogen.core.models import Card, Frame, ScanPage
from kartenbogen.core.units import format_cm, format_number, format_size_cm
from kartenbogen.layout.pack import Cut

APP_NAME = "Kartenbogen"
NAV_SHEET = "Karten und Bogen"
NAV_CROP = "Zuschneiden"
LABELS = "Labels"
ALL = "Alle"
WITHOUT_LABEL = "Ohne Label"
ADD_SCANS = "Scans hinzufügen"
SETTINGS = "Einstellungen"
NEW_SCANS = "Neue Scans"
DONE_SCANS = "Fertig"
CANCEL = "Abbrechen"
SAVE = "Speichern"
CHOOSE_FOLDER = "Ordner wählen"
SCAN_FILTER = "Scans (*.pdf *.jpg *.jpeg *.png *.tif *.tiff)"

# Cards
SELECT_ALL = "Alle wählen"
SELECT_NONE = "Keine wählen"
NEW_LABEL = "+ Neu"
NEW_LABEL_TITLE = "Neues Label"
NEW_LABEL_PROMPT = "Name des Labels, zum Beispiel «floral»:"
NO_CARDS = (
    "Hier erscheinen deine Karten.\n\n"
    "Füge links unten Scans hinzu oder ziehe Dateien in dieses Fenster. "
    "Danach schneidest du sie unter «Zuschneiden» zu."
)
NO_CARDS_WITH_LABEL = "Noch keine Karte hat dieses Label."
RENAME = "Umbenennen …"
RENAME_CARD_TITLE = "Karte umbenennen"
RENAME_CARD_PROMPT = "Name der Karte:"
RENAME_LABEL_TITLE = "Label umbenennen"
TURN_RIGHT = "Nach rechts drehen"
TURN_LEFT = "Nach links drehen"
CROP_AGAIN = "Neu zuschneiden"
DELETE = "Löschen …"
DELETE_LABEL = "Label löschen …"
DELETE_CONFIRM = "Löschen"
CLEAR_SELECTION = "Auswahl aufheben"

# Sheet
CHOOSE_CARDS = "Wähle links eine oder mehrere Karten aus.\nDer Bogen füllt sich dann von selbst."
PAPER = "Papier"
PORTRAIT = "Hoch"
LANDSCAPE = "Quer"
MARKS = "Schnittzeichen"
MARKS_CORNERS = "Eckmarken"
MARKS_DASHED = "Gestrichelte Linie"
MARGIN = "Rand"
GAP = "Abstand"
BLEED = "Beschnitt"
BLEED_TIP = (
    "Das Bild läuft über die Schnittkante hinaus. So bleibt kein weisser Rand, "
    "wenn der Schnitt nicht ganz genau sitzt."
)
ON_SHEET = "Auf dem Bogen"
FILL_SHEET = "Bogen füllen"
SCALE_BAR = "Massstab 100 mm"
SCALE_BAR_TIP = "Druckt eine Linie, an der du die Druckgrösse nachmessen kannst."
CUT_PLAN = "Schnittplan dazu"
CUT_PLAN_TIP = "Speichert ein zweites PDF mit nummerierten Schnitten."
PRINT = "Drucken"
SAVE_PDF = "PDF speichern"
PDF_FILTER = "PDF (*.pdf)"
NO_ROOM_FOR_MARKS = "Für die Schnittzeichen ist kaum Platz. Wähle mehr Rand."
WORKING_PDF = "Das PDF wird erstellt …"
WORKING_PRINT = "Der Druck wird vorbereitet …"
PRINT_SENT = "An den Drucker gesendet."
PLAN_SUFFIX = " Schnittplan"

# Crop
CHOOSE_FORMAT = "Format wählen"
CUSTOM_SIZE = "Eigene Masse in cm"
APPLY = "Übernehmen"
STRAIGHTEN = "Gerade richten"
TURN_IMAGE = "Bild drehen"
ADD_FRAME = "Rahmen hinzufügen"
REMOVE_FRAME = "Rahmen löschen"
DETECT_AGAIN = "Neu erkennen"
RESOLUTION = "Auflösung"
DPI = " dpi"
NO_SCANS = (
    "Füge links unten Scans hinzu oder ziehe Dateien in dieses Fenster.\n\n"
    "Tipps: Lege die Karten mindestens 5 mm vom Rand des Scanners weg. "
    "Mit einem dunklen Karton dahinter klappt die Erkennung am besten."
)
LOADING = "Der Scan wird geladen …"
SAVING = "Karten werden gespeichert …"
SAVE_CERTAIN_TIP = "Speichert alle neuen Seiten, bei denen kein Rahmen zu prüfen ist."

# Settings
LIBRARY_FOLDER = "Ordner für die Karten"
INBOX_FOLDER = "Eingangsordner für neue Scans"
INBOX_HINT = "Scans in diesem Ordner liest die App von selbst ein. Die Dateien bleiben dort liegen."
INBOX_DEFAULT = "Vorgabe"
CARD_FORMATS = "Kartenformate"
FORMAT_COLUMNS = ("Name", "Breite in cm", "Höhe in cm")
ADD_FORMAT = "Format hinzufügen"
REMOVE_FORMAT = "Format entfernen"
NEW_FORMAT = "Neues Format"
INSET = "Einzug beim Zuschneiden"
INSET_HINT = "Schneidet den feinen Schatten am Kartenrand weg."
FORMAT_ERROR = "Bitte gib jedem Format einen Namen und Masse zwischen 1 und 100 cm."

# First start
WELCOME_TITLE = "Willkommen bei Kartenbogen"
WELCOME = (
    "Wo sollen deine Karten gespeichert werden? Die App legt in diesem Ordner "
    "alles als normale Dateien ab. Nichts verlässt deinen Computer."
)
START = "Los geht’s"
DEFAULT_FOLDER = "Meine Karten"

# Errors
ERROR = "Das hat nicht geklappt"
LIBRARY_ERROR = (
    "Der Ordner «{folder}» kann nicht geöffnet werden. "
    "Ist das Laufwerk verbunden? Du kannst auch einen anderen Ordner wählen."
)
SAVE_ERROR = "Speichern war nicht möglich: {error}"
PDF_ERROR = (
    "Das PDF konnte nicht gespeichert werden. Ist die Datei noch in einem anderen "
    "Programm geöffnet?\n\n{error}"
)
PRINT_ERROR = "Drucken war nicht möglich: {error}"
SCAN_OPEN_ERROR = "Der Scan kann nicht geöffnet werden: {error}"


def plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def cards(count: int) -> str:
    return plural(count, "Karte", "Karten")


def assign_label(count: int) -> str:
    return f"{cards(count)} ausgewählt: Label geben"


def paper_name(width_mm: float, height_mm: float) -> str:
    paper = paper_for_size(width_mm, height_mm)
    return paper.name if paper else format_size_cm(width_mm, height_mm)


def sheet_info(count: int, paper: str, share: float) -> str:
    return f"{cards(count)} auf {paper}, {round(share * 100)} % belegt"


def sheet_number(index: int, total: int) -> str:
    return f"Bogen {index} von {total}"


def more_sheets(count: int, sheets: int) -> str:
    on = "einen weiteren Bogen" if sheets == 1 else f"{sheets} weitere Bogen"
    verb = "kommt" if count == 1 else "kommen"
    return f"{cards(count)} {verb} auf {on}."


def too_large(titles: list[str]) -> str:
    names = ", ".join(f"«{title}»" for title in titles)
    verb = "ist" if len(titles) == 1 else "sind"
    return f"{names} {verb} zu gross für dieses Papier."


def millimetres(value: float) -> str:
    return f"{format_number(value, 1)} mm"


def degrees(value: float) -> str:
    return f"{format_number(value, 1)}°"


def card_tip(card: Card) -> str:
    lines = [card.title, format_size_cm(*card.size_mm)]
    if card.labels:
        lines.append(", ".join(card.labels))
    if card.dpi < 290:
        lines.append(f"Nur {round(card.dpi)} dpi, im Druck eventuell unscharf")
    return "\n".join(lines)


def page_name(page: ScanPage) -> str:
    return f"Seite {page.index + 1}"


def page_status(page: ScanPage) -> str:
    doubtful = sum(not frame.certain for frame in page.frames)
    if not page.frames:
        return "prüfen"
    if doubtful:
        return f"{doubtful} Rahmen prüfen"
    return cards(len(page.frames))


def save_cards(count: int) -> str:
    return f"{cards(count)} speichern" if count else "Karten speichern"


def save_certain(pages: int) -> str:
    return f"{plural(pages, 'Seite', 'Seiten')} speichern"


def cards_saved(count: int) -> str:
    return f"{cards(count)} gespeichert."


def low_resolution(frame: Frame, dpi: float) -> str:
    return f"Nur {round(dpi)} dpi in Druckgrösse. Für scharfe Drucke mit 300 dpi scannen."


def importing(index: int, total: int) -> str:
    return f"Lese Scan {index} von {total} …" if total > 1 else "Lese den Scan …"


def import_result(pages: int, known: int, failed: list[str]) -> str:
    parts = []
    if pages:
        verb = "ist" if pages == 1 else "sind"
        parts.append(f"{plural(pages, 'Seite', 'Seiten')} {verb} bereit zum Zuschneiden.")
    if known:
        verb = "ist" if known == 1 else "sind"
        parts.append(f"{plural(known, 'Scan', 'Scans')} {verb} schon vorhanden.")
    if failed:
        parts.append(f"Nicht lesbar: {', '.join(failed)}")
    return " ".join(parts)


def unreadable(count: int) -> str:
    verb = "konnte" if count == 1 else "konnten"
    return f"{plural(count, 'Datei', 'Dateien')} im Kartenordner {verb} nicht gelesen werden."


def delete_cards(count: int) -> str:
    what = "Diese Karte" if count == 1 else f"Diese {count} Karten"
    return f"{what} löschen? Die Dateien kommen in den Ordner «papierkorb»."


def delete_label(name: str, count: int) -> str:
    return f"Das Label «{name}» löschen? Die {cards(count)} damit bleiben erhalten."


def pdf_saved(name: str) -> str:
    return f"«{name}» gespeichert."


def sheet_file_name(paper: str, date: str) -> str:
    return f"Kartenbogen {paper.replace(' × ', 'x')} {date}"


def cut_plan_page(number: int, total: int) -> str:
    return "Schnittplan" if total == 1 else f"Schnittplan, Bogen {number} von {total}"


def cut_plan_line(number: int, cut: Cut) -> str:
    side = "links" if cut.vertical else "oben"
    return f"{number}. {format_cm(round(cut.position, 1))} cm von {side}"
