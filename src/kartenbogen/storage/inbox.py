"""Find new scans in the inbox folder.

The folder is polled instead of watched: that also works on network drives and
makes it simple to wait for files that are still being copied.
"""

from pathlib import Path

SCAN_SUFFIXES = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


class Inbox:
    """Reports each file once, after its size and time stay the same for one poll."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._seen: dict[Path, tuple[int, int]] = {}
        self._reported: dict[Path, tuple[int, int]] = {}

    def poll(self) -> list[Path]:
        current: dict[Path, tuple[int, int]] = {}
        try:
            entries = sorted(self.folder.iterdir())
        except OSError:
            return []
        for path in entries:
            if path.suffix.lower() not in SCAN_SUFFIXES or path.name.startswith((".", "~")):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            if stat.st_size:
                current[path] = (stat.st_size, stat.st_mtime_ns)
        ready = [
            path
            for path, state in current.items()
            if self._seen.get(path) == state and self._reported.get(path) != state
        ]
        self._seen = current
        self._reported = {p: s for p, s in self._reported.items() if p in current}
        self._reported.update({path: current[path] for path in ready})
        return ready
