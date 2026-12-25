"""Per-computer settings: which library folder is open."""

import os
from pathlib import Path

import platformdirs
from pydantic import BaseModel, ValidationError

from kartenbogen.storage.files import read_json, write_json


class AppConfig(BaseModel):
    library_folder: str | None = None
    inbox_folder: str | None = None


def config_path() -> Path:
    override = os.environ.get("KARTENBOGEN_CONFIG")
    if override:
        return Path(override)
    return Path(platformdirs.user_config_dir("kartenbogen", appauthor=False)) / "config.json"


def load_config() -> AppConfig:
    try:
        return read_json(config_path(), AppConfig)
    except (OSError, ValidationError):
        return AppConfig()


def save_config(config: AppConfig) -> None:
    write_json(config_path(), config)
