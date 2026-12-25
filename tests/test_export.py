import io

import numpy as np
import pikepdf
import pypdfium2
import pytest
from PIL import Image

from kartenbogen.core.models import MarkStyle, SheetSettings
from kartenbogen.export.pdf import CardImage, CutPlanTexts, cut_plan_pdf, sheets_pdf
from kartenbogen.layout.pack import SheetItem, arrange

SCALE = 10  # pixels per mm


def make_card(folder, name, size_mm, color):
    """A card with a frame of its own color and a black corner at the top left."""
    pixels = np.full((round(size_mm[1] * 6), round(size_mm[0] * 6), 3), 255, np.uint8)
    pixels[:18], pixels[-18:], pixels[:, :18], pixels[:, -18:] = (color,) * 4
    pixels[:60, :60] = 0
    path = folder / f"{name}.png"
    Image.fromarray(pixels).save(path)
    return CardImage(path, name, size_mm)


def render(pdf, page=0):
    document = pypdfium2.PdfDocument(pdf)
    image = document[page].render(scale=SCALE * 25.4 / 72).to_numpy()[:, :, ::-1]
    return image.astype(int)


def layout(cards, settings):
    items = [SheetItem(key, *card.size_mm) for key, card in cards.items()]
    return arrange(items, settings).sheets


@pytest.mark.parametrize("bleed", [0, 2])
def test_page_and_cards_have_the_exact_size(tmp_path, bleed):
    cards = {
        "red": make_card(tmp_path, "red", (150, 100), (220, 0, 0)),
        "blue": make_card(tmp_path, "blue", (55, 200), (0, 0, 220)),
    }
    settings = SheetSettings(bleed_mm=bleed)
    sheets = layout(cards, settings)
    pdf = sheets_pdf(sheets, cards, settings)
    with pikepdf.open(io.BytesIO(pdf)) as document:
        box = [float(v) for v in document.pages[0].MediaBox]
    assert box == pytest.approx([0, 0, 297 / 25.4 * 72, 420 / 25.4 * 72], abs=0.01)

    image = render(pdf)
    assert image.shape[1] == pytest.approx(2970, abs=1)
    for placement in sheets[0].placements:
        r = placement.rect
        channel = 0 if placement.key == "red" else 2
        colored = (image[:, :, channel] > 150) & (image[:, :, 1] < 90)
        row = colored[round((r.y + r.height / 2) * SCALE)]
        column = colored[:, round((r.x + r.width / 2) * SCALE)]
        for line, start, end in ((row, r.x, r.right), (column, r.y, r.bottom)):
            # With bleed the next card may start right behind the edge.
            slack = 0 if bleed else 0.5
            window = np.flatnonzero(line[: round((end + bleed + slack) * SCALE)])
            window = window[window >= round((start - bleed - slack) * SCALE)]
            assert window[0] / SCALE == pytest.approx(start - bleed, abs=0.11)
            assert (window[-1] + 1) / SCALE == pytest.approx(end + bleed, abs=0.11)


def test_repeated_cards_are_stored_once(tmp_path):
    cards = {"a": make_card(tmp_path, "a", (150, 100), (220, 0, 0))}
    settings = SheetSettings()
    sheets = layout(cards, settings)
    with pikepdf.open(io.BytesIO(sheets_pdf(sheets, cards, settings))) as document:
        images = document.pages[0].get_images()
        assert len(sheets[0].placements) == 6
        assert len(images) == 1


def test_marks_and_scale_bar_are_drawn(tmp_path):
    cards = {"a": make_card(tmp_path, "a", (150, 100), (255, 255, 255))}
    pages = []
    for marks in MarkStyle:
        settings = SheetSettings(marks=marks, scale_bar=True)
        sheets = layout(cards, settings)
        pages.append(render(sheets_pdf(sheets, cards, settings)))
    assert not np.array_equal(*pages)
    bar = pages[0][round((420 - 2.2) * SCALE) + np.arange(-2, 3)].min((0, 2)) < 160
    dark = np.flatnonzero(bar[900:2080]) + 900
    assert dark[0] / SCALE == pytest.approx(98.5, abs=0.2)


def test_cut_plan_has_a_page_per_sheet(tmp_path):
    cards = {str(i): make_card(tmp_path, str(i), (150, 100), (0, 200, 0)) for i in range(8)}
    sheets = layout(cards, SheetSettings())
    texts = CutPlanTexts("Plan", lambda n, total: f"{n}/{total}", lambda n, cut: f"{n}.")
    document = pypdfium2.PdfDocument(cut_plan_pdf(sheets, cards, texts))
    assert len(document) == 2
    text = document[0].get_textpage().get_text_range()
    assert f"{len(sheets[0].cuts)}." in text
