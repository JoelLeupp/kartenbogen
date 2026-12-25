"""Safe file operations."""

import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def _patiently(action: Callable[[], object]) -> None:
    """Repeat an action for a moment while another program or thread has the file open.

    Windows refuses to replace or delete open files. Virus scanners and previews
    open new files for a short time.
    """
    for pause in (0.02, 0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            action()
            return
        except PermissionError:
            time.sleep(pause)
    action()


def replace_file(source: Path, target: Path) -> None:
    _patiently(lambda: os.replace(source, target))


def delete_file(path: Path) -> None:
    _patiently(lambda: path.unlink(missing_ok=True))


def write_bytes_atomic(path: Path, data: bytes) -> None:
    """Write to a temporary file in the same folder, then replace the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # mkstemp creates private files; the library may be shared.
        if os.name == "posix":
            temporary.chmod(0o644)
        replace_file(temporary, path)
    except BaseException:
        delete_file(temporary)
        raise


def write_json(path: Path, model: BaseModel) -> None:
    text = json.dumps(model.model_dump(mode="json"), ensure_ascii=False, indent=2)
    write_bytes_atomic(path, (text + "\n").encode("utf-8"))


def read_json[ModelT: BaseModel](path: Path, model: type[ModelT]) -> ModelT:
    return model.model_validate_json(path.read_bytes())


def sha256_of(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def slugify(text: str, fallback: str = "karte") -> str:
    lowered = text.lower().translate(_UMLAUTS)
    ascii_text = unicodedata.normalize("NFKD", lowered).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")[:60].strip("-")
    return slug or fallback


def unique_path(folder: Path, stem: str, suffix: str) -> Path:
    """Return a path in folder that is free, also for a JSON file beside it."""
    number = 1
    while True:
        name = stem if number == 1 else f"{stem}-{number}"
        path = folder / f"{name}{suffix}"
        if not path.exists() and not (folder / f"{name}.json").exists():
            return path
        number += 1
