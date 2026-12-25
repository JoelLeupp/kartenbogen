"""Read pages of scanned files as sRGB images."""

import io
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pikepdf
import pypdfium2
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from kartenbogen.core.units import MM_PER_INCH, PT_PER_INCH

log = logging.getLogger(__name__)

# An A3 scan with 1200 dpi has about 280 million pixels.
Image.MAX_IMAGE_PIXELS = 300_000_000

FALLBACK_DPI = 300.0
_COMMON_DPI = (150, 200, 240, 300, 400, 600, 800, 1200)
_SCANNER_WIDTHS_MM = (210.0, 215.9, 297.0)
_SRGB = ImageCms.createProfile("sRGB")


# PDFium must not be used by two threads at the same time.
PDFIUM_LOCK = threading.Lock()


class ScanError(Exception):
    """The file cannot be read as a scan."""


@dataclass
class PageImage:
    pixels: np.ndarray  # height x width x 3, uint8, sRGB
    dpi: float


def guess_dpi(width_px: int, height_px: int, stated: float | None) -> float:
    """Find the real resolution. Many scanner apps write a wrong value."""
    if stated:
        for dpi in _COMMON_DPI:
            if abs(stated - dpi) <= 1:
                return float(dpi)
    for side in (width_px, height_px):
        for dpi in (300, 600, 400, 200, 1200, 150, 240, 800):
            for width_mm in _SCANNER_WIDTHS_MM:
                if abs(side / dpi * MM_PER_INCH - width_mm) < 0.6:
                    return float(dpi)
    return float(stated) if stated and 100 <= stated <= 2400 else FALLBACK_DPI


def page_count(path: Path) -> int:
    try:
        if path.suffix.lower() == ".pdf":
            with pikepdf.open(path) as pdf:
                return len(pdf.pages)
        with Image.open(path) as image:
            return getattr(image, "n_frames", 1)
    except (OSError, pikepdf.PdfError, UnidentifiedImageError, ValueError) as error:
        raise ScanError(str(error)) from error


def load_page(path: Path, index: int = 0) -> PageImage:
    try:
        if path.suffix.lower() == ".pdf":
            with PDFIUM_LOCK:
                image, stated = _load_pdf_page(path, index)
        else:
            image, stated = _load_image(path, index)
        pixels = np.asarray(to_srgb(image))
    except (
        OSError,
        pikepdf.PdfError,
        pypdfium2.PdfiumError,
        UnidentifiedImageError,
        Image.DecompressionBombError,
        ValueError,
        IndexError,
    ) as error:
        raise ScanError(str(error)) from error
    height, width = pixels.shape[:2]
    return PageImage(pixels, guess_dpi(width, height, stated))


def to_srgb(image: Image.Image) -> Image.Image:
    """Convert any image to sRGB. Transparent parts become white."""
    profile = image.info.get("icc_profile")
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        layer = image.convert("RGBA")
        white = Image.new("RGBA", layer.size, "white")
        image = Image.alpha_composite(white, layer).convert("RGB")
    elif image.mode.startswith("I;16"):
        image = Image.fromarray((np.asarray(image) >> 8).astype(np.uint8))
        profile = None
    if profile and image.mode in ("RGB", "CMYK", "L"):
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            return ImageCms.profileToProfile(image, source, _SRGB, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError) as error:
            log.warning("Ignored a broken color profile: %s", error)
    return image if image.mode == "RGB" else image.convert("RGB")


def _load_image(path: Path, index: int) -> tuple[Image.Image, float | None]:
    with Image.open(path) as image:
        image.seek(index)
        stated = image.info.get("dpi", (None,))[0]
        turned = ImageOps.exif_transpose(image)
        turned.load()
        return turned, float(stated) if stated else None


def _load_pdf_page(path: Path, index: int) -> tuple[Image.Image, float | None]:
    document = pypdfium2.PdfDocument(path)
    try:
        page = document[index]
        width_pt, height_pt = page.get_size()
        overview = page.render(scale=100 / max(width_pt, height_pt)).to_pil().convert("L")
        image = _embedded_image(path, index, overview)
        if image is None:
            scale = min(FALLBACK_DPI / PT_PER_INCH, 20_000 / max(width_pt, height_pt))
            image = page.render(scale=scale).to_pil().convert("RGB")
    finally:
        document.close()
    return image, image.width / width_pt * PT_PER_INCH


def _embedded_image(path: Path, index: int, overview: Image.Image) -> Image.Image | None:
    """Return the scan inside a PDF page with its original pixels.

    Only if the page shows nothing but this one image, otherwise None.
    """
    with pikepdf.open(path) as pdf:
        page = pdf.pages[index]
        images = list(page.get_images().values())
        if len(images) != 1:
            return None
        try:
            embedded = pikepdf.PdfImage(images[0])
            image = embedded.as_pil_image()
            image.load()
            if "icc_profile" not in image.info and embedded.icc is not None:
                image.info["icc_profile"] = embedded.icc.tobytes()
        except (pikepdf.PdfError, NotImplementedError, OSError, ValueError, TypeError) as error:
            log.info("Rendering the page instead: %s", error)
            return None
        turns = int(page.obj.get("/Rotate", 0)) // 90 % 4
    if turns:
        info = image.info
        image = image.rotate(-90 * turns, expand=True)
        image.info.update(info)
    if abs(image.width / image.height - overview.width / overview.height) > 0.03:
        return None
    small = to_srgb(image.resize(overview.size, Image.Resampling.BOX)).convert("L")
    difference = np.abs(np.asarray(small, np.float32) - np.asarray(overview, np.float32))
    return image if difference.mean() < 6 else None
