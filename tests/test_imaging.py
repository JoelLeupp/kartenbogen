import os
from pathlib import Path

import numpy as np
import pikepdf
import pytest
from PIL import Image
from synthetic import add_card_on_dark, add_white_card, white_page

from kartenbogen.core.formats import default_card_formats
from kartenbogen.core.geometry import corners, effective_dpi, make_frame, resize_from_corner
from kartenbogen.core.models import PageStatus
from kartenbogen.imaging.crop import card_size_mm, crop_card
from kartenbogen.imaging.detect import detect_cards
from kartenbogen.imaging.load import PageImage, ScanError, guess_dpi, load_page, page_count
from kartenbogen.service import import_scan, save_page
from kartenbogen.storage.library import Library

POSTCARD, A6, BOOKMARK = default_card_formats()
FORMATS = default_card_formats()
HALF_MM = 0.5 / 25.4 * 300


def worst_corner(found, expected):
    return np.abs(np.array(corners(found)) - np.array(corners(expected))).max()


@pytest.mark.parametrize("count", [1, 2, 3, 4, 5])
def test_white_bookmarks_on_white(count):
    page = white_page(seed=count)
    angles = [0.5, -0.4, 0.0, 0.9, -0.7]
    expected = [
        add_white_card(page, BOOKMARK, (1240, 400 + 670 * i), angle=angles[i], seed=i)
        for i in range(count)
    ]
    found = detect_cards(PageImage(page, 300), FORMATS)
    assert [f.format_id for f in found] == [BOOKMARK.id] * count
    assert all(f.certain for f in found)
    for frame, card in zip(found, expected, strict=True):
        assert worst_corner(frame, card) < HALF_MM


def test_white_postcards_on_white():
    page = white_page()
    expected = [
        add_white_card(page, POSTCARD, (1100, 800), angle=1.8),
        add_white_card(page, POSTCARD, (1200, 2300), angle=-0.3, seed=2),
    ]
    found = detect_cards(PageImage(page, 300), FORMATS)
    assert [f.format_id for f in found] == [POSTCARD.id] * 2
    for frame, card in zip(found, expected, strict=True):
        assert worst_corner(frame, card) < HALF_MM


def test_card_cut_off_by_the_scan_edge_is_suggested_for_review():
    page = white_page()
    add_white_card(page, BOOKMARK, (1240, 320))
    page[:14] = 90
    expected = add_white_card(page, BOOKMARK, (1240, 1020), seed=3)
    found = detect_cards(PageImage(page, 300), FORMATS)
    assert [f.certain for f in found] == [False, True]
    assert abs(found[0].center_px[1] - 320) < 40
    assert worst_corner(found[1], expected) < HALF_MM


def test_cards_on_dark_background_at_600_dpi():
    page = np.full((5600, 4960, 3), 40, np.uint8)
    expected = [
        add_card_on_dark(page, POSTCARD, (2400, 1400), 600, angle=12),
        add_card_on_dark(page, BOOKMARK, (2480, 4300), 600, angle=-5),
    ]
    found = detect_cards(PageImage(page, 600), FORMATS)
    assert [f.format_id for f in found] == [POSTCARD.id, BOOKMARK.id]
    for frame, card in zip(found, expected, strict=True):
        assert worst_corner(frame, card) < 2 * HALF_MM


def test_empty_page_has_no_cards():
    assert detect_cards(PageImage(white_page(), 300), FORMATS) == []


def test_crop_straightens_turns_and_keeps_size():
    page = np.full((3000, 3000, 3), 40, np.uint8)
    frame = add_card_on_dark(page, POSTCARD, (1500, 1500), angle=7)
    image = crop_card(page, frame, inset_mm=0.5)
    assert image.shape == (1181, 1772, 3)
    border = np.concatenate([image[0], image[-1], image[:, 0], image[:, -1]])
    assert border.min() > 240
    frame.quarter_turns = 1
    assert crop_card(page, frame).shape == (1772, 1181, 3)
    assert card_size_mm(frame) == (100, 150)


def test_quarter_turn_is_clockwise():
    page = np.zeros((200, 300, 3), np.uint8)
    page[:50, :50] = 255
    frame = make_frame(POSTCARD, (150, 100), 50.8)
    frame.quarter_turns = 1
    image = crop_card(page, frame)
    assert image[5, -5].min() > 200
    assert image[5, 5].max() < 50


def test_resize_from_corner_keeps_opposite_corner_and_ratio():
    frame = make_frame(BOOKMARK, (1000, 1000), 300, angle_deg=10)
    before = corners(frame)
    target = (before[2][0] + 100, before[2][1] + 30)
    resize_from_corner(frame, 2, target)
    assert corners(frame)[0] == pytest.approx(before[0])
    assert frame.size_px[0] / frame.size_px[1] == pytest.approx(200 / 55)
    assert effective_dpi(frame) > 300


@pytest.mark.parametrize(
    ("size", "stated", "expected"),
    [
        ((2480, 3488), 498.3, 300),
        ((2480, 1616), 353.7, 300),
        ((4960, 7015), None, 600),
        ((1000, 900), 300, 300),
        ((1000, 900), 72, 300),
        ((1000, 900), 350, 350),
    ],
)
def test_guess_dpi(size, stated, expected):
    assert guess_dpi(*size, stated) == expected


def make_pdf(path, image, page_size=(358.35, 504), rotate=0, copies=1):
    jpeg = path.with_suffix(".tmp.jpg")
    Image.fromarray(image).save(jpeg, quality=95)
    with pikepdf.new() as pdf:
        picture = pikepdf.Stream(pdf, jpeg.read_bytes())
        for key, value in dict(
            Type=pikepdf.Name.XObject,
            Subtype=pikepdf.Name.Image,
            Width=image.shape[1],
            Height=image.shape[0],
            ColorSpace=pikepdf.Name.DeviceRGB,
            BitsPerComponent=8,
            Filter=pikepdf.Name.DCTDecode,
        ).items():
            picture[f"/{key}"] = value
        for _ in range(copies):
            page = pdf.add_blank_page(page_size=page_size)
            page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im0=picture))
            page.Contents = pikepdf.Stream(
                pdf, f"q {page_size[0]} 0 0 {page_size[1]} 0 0 cm /Im0 Do Q".encode()
            )
            if rotate:
                page.Rotate = rotate
        pdf.save(path)
    jpeg.unlink()
    return path


def test_pdf_gives_the_original_pixels(tmp_path):
    image = white_page()
    add_white_card(image, POSTCARD, (1100, 800))
    path = make_pdf(tmp_path / "scan.pdf", image, copies=2)
    assert page_count(path) == 2
    page = load_page(path, 1)
    assert page.pixels.shape == (3488, 2480, 3)
    assert page.dpi == 300


def test_rotated_pdf_page_is_turned(tmp_path):
    image = np.full((400, 200, 3), 255, np.uint8)
    image[:100, :100] = (200, 0, 0)
    path = make_pdf(tmp_path / "scan.pdf", image, page_size=(200, 400), rotate=90)
    page = load_page(path)
    assert page.pixels.shape == (200, 400, 3)
    assert page.pixels[50, 350, 1] < 60
    assert page.pixels[50, 50, 1] > 200


def test_exif_rotation_and_transparency(tmp_path):
    image = Image.new("RGB", (60, 40), "white")
    exif = image.getexif()
    exif[0x0112] = 6
    image.save(tmp_path / "a.jpg", exif=exif)
    assert load_page(tmp_path / "a.jpg").pixels.shape == (60, 40, 3)
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(tmp_path / "b.png")
    assert load_page(tmp_path / "b.png").pixels.min() == 255


def test_unreadable_file_leaves_no_trace(tmp_path):
    library = Library.open(tmp_path / "lib")
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf")
    with pytest.raises(ScanError):
        import_scan(library, broken)
    assert not list((library.root / "originale").iterdir())


def test_import_and_save_page(tmp_path):
    library = Library.open(tmp_path / "lib")
    image = white_page()
    add_white_card(image, POSTCARD, (1100, 800))
    add_white_card(image, POSTCARD, (1100, 2300), seed=5)
    source = tmp_path / "Blumen.png"
    Image.fromarray(image).save(source, dpi=(300, 300))

    scan, new = import_scan(library, source)
    assert new
    assert import_scan(library, source) == (scan, False)
    page = scan.pages[0]
    page.frames[1].quarter_turns = 1
    pixels = load_page(library.scan_path(scan)).pixels
    cards = save_page(library, scan, page, pixels)
    assert [card.size_mm for card in cards] == [(150, 100), (100, 150)]
    with Image.open(library.image_path(cards[0])) as saved:
        assert saved.size == (1772, 1181)
        assert saved.info["dpi"][0] == pytest.approx(300, abs=0.1)

    library.rename_card(cards[0], "Mohn")
    page.frames[0].quarter_turns = 2
    again = save_page(library, scan, page, pixels)
    assert [card.id for card in again] == [card.id for card in cards]
    assert library.cards[cards[0].id].title == "Mohn"
    assert Library.open(library.root).scans[scan.id].pages[0].status == PageStatus.DONE


@pytest.mark.skipif("KARTENBOGEN_SAMPLES" not in os.environ, reason="no local sample scans")
def test_real_samples():
    """The sample scans stay outside the repository: 38 cards on 13 pages."""
    found = []
    for path in sorted(Path(os.environ["KARTENBOGEN_SAMPLES"]).glob("*.pdf")):
        for index in range(page_count(path)):
            found += detect_cards(load_page(path, index), FORMATS)
    assert sum(frame.certain for frame in found) >= 36
    assert len(found) == 38
