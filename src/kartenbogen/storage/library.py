"""The library folder: cards, scans and settings as plain files.

Layout::

    library.json          formats, labels, sheet settings
    eingang/              watched folder for new scans
    originale/            untouched scans, each with a .json file
    postkarten/ ...       cropped cards: .png + .json
    druckbogen/           finished PDFs
    papierkorb/           deleted cards
"""

import logging
import os
import shutil
import tempfile
import threading
from collections.abc import Iterable
from pathlib import Path

from pydantic import ValidationError

from kartenbogen.core.formats import CUSTOM_FOLDER, default_card_formats, find_format
from kartenbogen.core.models import Card, CardFormat, CardSource, LibraryData, Scan
from kartenbogen.storage.files import (
    read_json,
    sha256_of,
    slugify,
    unique_path,
    write_bytes_atomic,
    write_json,
)

log = logging.getLogger(__name__)

LIBRARY_FILE = "library.json"
INBOX = "eingang"
ORIGINALS = "originale"
SHEETS = "druckbogen"
TRASH = "papierkorb"
THUMBNAILS = ".vorschau"
_NOT_CARD_FOLDERS = {INBOX, ORIGINALS, SHEETS, TRASH, THUMBNAILS}


class LibraryError(Exception):
    """The library folder cannot be used."""


class Library:
    """Cards and scans of one folder, kept in memory and written on change."""

    def __init__(self, root: Path, data: LibraryData) -> None:
        self.root = root
        self.data = data
        self.cards: dict[str, Card] = {}
        self.scans: dict[str, Scan] = {}
        self.unreadable: list[Path] = []
        self._folders: dict[str, Path] = {}
        self._lock = threading.RLock()

    @classmethod
    def open(cls, root: Path) -> "Library":
        """Open a library folder and create what is missing."""
        file = root / LIBRARY_FILE
        for name in (INBOX, ORIGINALS, SHEETS):
            (root / name).mkdir(parents=True, exist_ok=True)
        if file.exists():
            try:
                data = read_json(file, LibraryData)
            except ValidationError as error:
                raise LibraryError(f"{file}: {error}") from error
        else:
            data = LibraryData(card_formats=default_card_formats())
            write_json(file, data)
        library = cls(root, data)
        library._load()
        return library

    def _load(self) -> None:
        for path in sorted((self.root / ORIGINALS).glob("*.json")):
            try:
                scan = read_json(path, Scan)
            except (OSError, ValidationError) as error:
                self._skip(path, error)
                continue
            self.scans[scan.id] = scan
        folders = (p for p in self.root.iterdir() if p.is_dir())
        for folder in sorted(p for p in folders if p.name not in _NOT_CARD_FOLDERS):
            for path in sorted(folder.glob("*.json")):
                try:
                    card = read_json(path, Card)
                except (OSError, ValidationError) as error:
                    self._skip(path, error)
                    continue
                if not (folder / card.image).is_file():
                    self._skip(path, "image is missing")
                    continue
                if card.id in self.cards:
                    self._skip(path, "duplicate id")
                    continue
                self.cards[card.id] = card
                self._folders[card.id] = folder
        used = {label for card in self.cards.values() for label in card.labels}
        missing = sorted(used - set(self.data.labels), key=str.casefold)
        if missing:
            self.data.labels = sorted([*self.data.labels, *missing], key=str.casefold)

    def _skip(self, path: Path, reason: object) -> None:
        log.warning("Skipped %s: %s", path, reason)
        self.unreadable.append(path)

    # Settings -----------------------------------------------------------

    @property
    def inbox(self) -> Path:
        return self.root / INBOX

    @property
    def sheets(self) -> Path:
        return self.root / SHEETS

    def save_data(self) -> None:
        with self._lock:
            write_json(self.root / LIBRARY_FILE, self.data)

    def format_by_id(self, format_id: str) -> CardFormat | None:
        return next((f for f in self.data.card_formats if f.id == format_id), None)

    def ensure_format(self, width_mm: float, height_mm: float) -> CardFormat:
        """Return the format with this size and create it if needed."""
        found = find_format(self.data.card_formats, width_mm, height_mm)
        if found:
            return found
        long, short = max(width_mm, height_mm), min(width_mm, height_mm)
        created = CardFormat(
            name="Eigenes Format", width_mm=long, height_mm=short, folder=CUSTOM_FOLDER
        )
        self.data.card_formats = [*self.data.card_formats, created]
        self.save_data()
        return created

    # Scans --------------------------------------------------------------

    def scan_path(self, scan: Scan) -> Path:
        return self.root / ORIGINALS / scan.file

    def find_scan(self, sha256: str) -> Scan | None:
        return next((s for s in list(self.scans.values()) if s.sha256 == sha256), None)

    def knows_file(self, path: Path) -> bool:
        try:
            return self.find_scan(sha256_of(path)) is not None
        except OSError:
            return False

    def add_original(self, source: Path) -> tuple[Scan, bool]:
        """Copy a file into the library. Returns the scan and whether it is new."""
        digest = sha256_of(source)
        with self._lock:
            known = self.find_scan(digest)
            if known:
                return known, False
            folder = self.root / ORIGINALS
            target = unique_path(folder, slugify(source.stem, "scan"), source.suffix.lower())
            handle, name = tempfile.mkstemp(dir=folder, prefix=".tmp-")
            os.close(handle)
            temporary = Path(name)
            try:
                shutil.copyfile(source, temporary)
                if sha256_of(temporary) != digest:
                    raise OSError(f"{source.name} changed while it was copied")
                if os.name == "posix":
                    temporary.chmod(0o644)
                os.replace(temporary, target)
            except BaseException:
                temporary.unlink(missing_ok=True)
                raise
            return Scan(file=target.name, name=source.stem, sha256=digest), True

    def discard_original(self, scan: Scan) -> None:
        """Remove the copy of a scan that turned out to be unreadable."""
        with self._lock:
            if scan.id not in self.scans:
                self.scan_path(scan).unlink(missing_ok=True)

    def save_scan(self, scan: Scan) -> None:
        with self._lock:
            path = self.scan_path(scan)
            write_json(path.with_suffix(".json"), scan)
            self.scans[scan.id] = scan

    # Cards --------------------------------------------------------------

    def image_path(self, card: Card) -> Path:
        return self._folders[card.id] / card.image

    def thumbnail_path(self, card: Card) -> Path:
        return self.root / THUMBNAILS / f"{card.id}.jpg"

    def next_title(self, base: str) -> str:
        """Return the base name with the next free number."""
        titles = {card.title for card in self.cards.values()}
        number = 1
        while f"{base} {number}" in titles:
            number += 1
        return f"{base} {number}"

    def add_card(
        self,
        png: bytes,
        card_format: CardFormat,
        size_mm: tuple[float, float],
        dpi: float,
        source: CardSource | None = None,
    ) -> Card:
        with self._lock:
            title = self.next_title(card_format.name)
            folder = self.root / slugify(card_format.folder, CUSTOM_FOLDER)
            path = unique_path(folder, slugify(title), ".png")
            write_bytes_atomic(path, png)
            card = Card(
                title=title,
                image=path.name,
                format_id=card_format.id,
                size_mm=size_mm,
                dpi=round(dpi, 1),
                source=source,
            )
            write_json(path.with_suffix(".json"), card)
            self.cards[card.id] = card
            self._folders[card.id] = folder
            return card

    def replace_image(
        self,
        card: Card,
        png: bytes,
        card_format: CardFormat,
        size_mm: tuple[float, float],
        dpi: float,
    ) -> None:
        """Store a new crop for a card that exists. Title and labels stay."""
        with self._lock:
            write_bytes_atomic(self.image_path(card), png)
            card.format_id = card_format.id
            card.size_mm = size_mm
            card.dpi = round(dpi, 1)
            self.save_card(card)
            self.thumbnail_path(card).unlink(missing_ok=True)

    def save_card(self, card: Card) -> None:
        with self._lock:
            write_json(self.image_path(card).with_suffix(".json"), card)

    def rename_card(self, card: Card, title: str) -> None:
        title = title.strip()
        if title:
            card.title = title
            self.save_card(card)

    def delete_card(self, card: Card) -> None:
        """Move a card into the trash folder of the library."""
        with self._lock:
            image = self.image_path(card)
            target = unique_path(self.root / TRASH, image.stem, image.suffix)
            target.parent.mkdir(exist_ok=True)
            os.replace(image, target)
            image.with_suffix(".json").unlink(missing_ok=True)
            trashed = card.model_copy(update={"image": target.name})
            write_json(target.with_suffix(".json"), trashed)
            self.thumbnail_path(card).unlink(missing_ok=True)
            del self.cards[card.id]
            del self._folders[card.id]
            for scan in self.scans.values():
                linked = [f for p in scan.pages for f in p.frames if f.card_id == card.id]
                for frame in linked:
                    frame.card_id = None
                if linked:
                    self.save_scan(scan)

    # Labels -------------------------------------------------------------

    def add_label(self, name: str) -> str | None:
        """Create a label and return it, or the existing one that differs only in case."""
        name = " ".join(name.split())
        if not name:
            return None
        for label in self.data.labels:
            if label.casefold() == name.casefold():
                return label
        self.data.labels = sorted([*self.data.labels, name], key=str.casefold)
        self.save_data()
        return name

    def set_label(self, cards: Iterable[Card], label: str, present: bool) -> None:
        for card in cards:
            if present and label not in card.labels:
                card.labels = sorted([*card.labels, label], key=str.casefold)
            elif not present and label in card.labels:
                card.labels = [item for item in card.labels if item != label]
            else:
                continue
            self.save_card(card)

    def rename_label(self, old: str, new: str) -> str:
        """Rename a label on all cards. Merges it if the new name exists."""
        new = " ".join(new.split())
        if not new or new == old:
            return old
        others = [label for label in self.data.labels if label != old]
        target = next((x for x in others if x.casefold() == new.casefold()), new)
        cards = [card for card in self.cards.values() if old in card.labels]
        self.data.labels = sorted({*others, target}, key=str.casefold)
        self.save_data()
        self.set_label(cards, target, True)
        self.set_label(cards, old, False)
        return target

    def delete_label(self, label: str) -> None:
        self.set_label(list(self.cards.values()), label, False)
        self.data.labels = [item for item in self.data.labels if item != label]
        self.save_data()

    def cards_sorted(self) -> list[Card]:
        with self._lock:
            return sorted(self.cards.values(), key=lambda card: (card.created, card.title))
