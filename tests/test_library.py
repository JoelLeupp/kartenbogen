import io
import os

import pytest
from PIL import Image

from kartenbogen.core.models import MarkStyle
from kartenbogen.storage import files
from kartenbogen.storage.inbox import Inbox
from kartenbogen.storage.library import Library, LibraryError


def png(color="red"):
    stream = io.BytesIO()
    Image.new("RGB", (30, 20), color).save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def library(tmp_path):
    return Library.open(tmp_path / "Meine Karten")


def add(library, count=1, format_index=0):
    card_format = library.data.card_formats[format_index]
    size = (card_format.width_mm, card_format.height_mm)
    return [library.add_card(png(), card_format, size, 300) for _ in range(count)]


def test_cards_and_settings_survive_a_restart(library):
    first, second = add(library, 2)
    library.add_label("floral")
    library.set_label([first, second], "floral", True)
    library.rename_card(first, "Mohnblume")
    library.data.sheet.marks = MarkStyle.DASHED
    library.save_data()

    again = Library.open(library.root)
    assert again.cards == library.cards
    assert again.data == library.data
    assert again.image_path(first).read_bytes() == png()
    assert again.image_path(first).parent.name == "postkarten"


def test_titles_are_numbered(library):
    assert [card.title for card in add(library, 2)] == ["Postkarte 1", "Postkarte 2"]
    assert add(library, 1, 2)[0].title == "Lesezeichen 1"


def test_interrupted_write_keeps_the_old_file(library, monkeypatch):
    card = add(library)[0]
    path = library.image_path(card).with_suffix(".json")
    before = path.read_bytes()

    def fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(files.os, "replace", fail)
    with pytest.raises(OSError):
        library.rename_card(card, "Neu")
    assert path.read_bytes() == before
    assert not list(path.parent.glob(".tmp-*"))


def test_replacing_waits_for_an_open_file(tmp_path, monkeypatch):
    path = tmp_path / "a.txt"
    path.write_bytes(b"old")
    attempts = []
    replace = os.replace

    def busy_twice(source, target):
        attempts.append(target)
        if len(attempts) < 3:
            raise PermissionError
        replace(source, target)

    monkeypatch.setattr(files.os, "replace", busy_twice)
    files.write_bytes_atomic(path, b"new")
    assert path.read_bytes() == b"new"


def test_label_for_many_cards_and_rename_merges(library):
    cards = add(library, 20)
    library.add_label("floral")
    library.add_label("Sommer")
    assert library.add_label("FLORAL") == "floral"
    library.set_label(cards, "floral", True)
    library.set_label(cards[:3], "Sommer", True)
    assert all("floral" in card.labels for card in Library.open(library.root).cards.values())

    library.rename_label("floral", "sommer")
    assert library.data.labels == ["Sommer"]
    assert all(card.labels == ["Sommer"] for card in cards)
    library.delete_label("Sommer")
    assert all(card.labels == [] for card in cards)


def test_deleted_card_moves_to_trash(library):
    card = add(library)[0]
    image = library.image_path(card)
    library.delete_card(card)
    assert not image.exists()
    assert (library.root / "papierkorb" / image.name).exists()
    assert not Library.open(library.root).cards


def test_original_is_copied_once(library, tmp_path):
    source = tmp_path / "Scan Frühling.png"
    source.write_bytes(png())
    scan, new = library.add_original(source)
    assert new
    library.save_scan(scan)
    assert library.scan_path(scan).name == "scan-fruehling.png"
    assert source.read_bytes() == library.scan_path(scan).read_bytes()
    assert library.add_original(source) == (scan, False)
    assert Library.open(library.root).scans == {scan.id: scan}


def test_broken_files_do_not_stop_the_library(library):
    add(library)
    (library.root / "postkarten" / "kaputt.json").write_text("{", encoding="utf-8")
    again = Library.open(library.root)
    assert len(again.cards) == 1
    assert [path.name for path in again.unreadable] == ["kaputt.json"]


def test_broken_library_file_is_reported_and_kept(library):
    file = library.root / "library.json"
    file.write_text("{", encoding="utf-8")
    with pytest.raises(LibraryError):
        Library.open(library.root)
    assert file.read_text(encoding="utf-8") == "{"


def test_custom_format_is_created_once(library):
    first = library.ensure_format(80, 120)
    assert (first.width_mm, first.height_mm) == (120, 80)
    assert library.ensure_format(120, 80) is first
    assert library.ensure_format(100, 150).id == "postcard-150x100"


def test_inbox_waits_for_files_that_still_grow(tmp_path):
    inbox = Inbox(tmp_path)
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"a")
    (tmp_path / "notes.txt").write_bytes(b"a")
    assert inbox.poll() == []
    path.write_bytes(b"ab")
    assert inbox.poll() == []
    assert inbox.poll() == [path]
    assert inbox.poll() == []
    path.write_bytes(b"abc")
    os.utime(path, (1, 1))
    assert inbox.poll() == []
    assert inbox.poll() == [path]
