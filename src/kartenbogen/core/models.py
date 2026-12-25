"""Data stored in the library folder, as plain JSON files."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1

Length = Annotated[float, Field(gt=0, le=2000, allow_inf_nan=False)]
Point = tuple[float, float]


def new_id() -> str:
    return uuid4().hex


def _now() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


class Model(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="ignore")


class CardFormat(Model):
    """A card size. The width is the longer side."""

    id: str = Field(default_factory=new_id)
    name: str
    width_mm: Length
    height_mm: Length
    folder: str = "karten"


class PaperFormat(Model):
    """A paper size in portrait orientation."""

    id: str
    name: str
    width_mm: Length
    height_mm: Length


class Frame(Model):
    """A card outline on a scanned page.

    `size_px` is measured along the rotated frame, `angle_deg` is clockwise on
    screen and `quarter_turns` turns the finished card clockwise.
    """

    id: str = Field(default_factory=new_id)
    center_px: Point
    size_px: tuple[Annotated[float, Field(gt=0)], Annotated[float, Field(gt=0)]]
    angle_deg: float = 0.0
    quarter_turns: int = 0
    format_id: str
    format_name: str
    size_mm: tuple[Length, Length]
    certain: bool = True
    card_id: str | None = None


class PageStatus(StrEnum):
    NEW = "new"
    DONE = "done"


class ScanPage(Model):
    index: int
    width_px: int
    height_px: int
    dpi: Annotated[float, Field(ge=30, le=5000)]
    status: PageStatus = PageStatus.NEW
    frames: list[Frame] = []

    @property
    def needs_review(self) -> bool:
        return not self.frames or any(not frame.certain for frame in self.frames)


class Scan(Model):
    schema_version: int = SCHEMA_VERSION
    id: str = Field(default_factory=new_id)
    file: str
    name: str
    sha256: str
    added: datetime = Field(default_factory=_now)
    pages: list[ScanPage] = []


class CardSource(Model):
    scan_id: str
    file: str
    page: int
    frame_id: str


class Card(Model):
    schema_version: int = SCHEMA_VERSION
    id: str = Field(default_factory=new_id)
    title: str
    image: str
    format_id: str
    size_mm: tuple[Length, Length]
    labels: list[str] = []
    source: CardSource | None = None
    dpi: float
    created: datetime = Field(default_factory=_now)

    @property
    def landscape(self) -> bool:
        return self.size_mm[0] >= self.size_mm[1]


class MarkStyle(StrEnum):
    CORNERS = "corners"
    DASHED = "dashed"


class SheetSettings(Model):
    """How cards are placed on the sheet. The paper size is as displayed."""

    paper_width_mm: Annotated[float, Field(ge=50, le=2000)] = 297.0
    paper_height_mm: Annotated[float, Field(ge=50, le=2000)] = 420.0
    margin_mm: Annotated[float, Field(ge=0, le=50)] = 5.0
    gap_mm: Annotated[float, Field(ge=0, le=50)] = 2.0
    bleed_mm: Annotated[float, Field(ge=0, le=10)] = 0.0
    marks: MarkStyle = MarkStyle.CORNERS
    fill: bool = True
    scale_bar: bool = False
    cut_plan: bool = False


class LibraryData(Model):
    """Contents of library.json."""

    schema_version: int = SCHEMA_VERSION
    card_formats: list[CardFormat]
    labels: list[str] = []
    sheet: SheetSettings = SheetSettings()
    crop_inset_mm: Annotated[float, Field(ge=0, le=5)] = 0.5
