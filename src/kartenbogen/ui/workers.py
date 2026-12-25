"""Run slow work outside the window thread."""

import logging
from collections.abc import Callable
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

log = logging.getLogger(__name__)


class _Job(QRunnable):
    def __init__(self, work: Callable[[], None]) -> None:
        super().__init__()
        self._work = work

    def run(self) -> None:
        self._work()


class Tasks(QObject):
    """A thread pool whose results arrive in the window thread."""

    _deliver = Signal(object)

    def __init__(self, parent: QObject | None = None, threads: int = 1) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(threads)
        self._deliver.connect(self._call)
        self.closed = False

    @Slot(object)
    def _call(self, callback: Callable[[], None]) -> None:
        if not self.closed:
            callback()

    def run(
        self,
        work: Callable[[], Any],
        done: Callable[[Any], None] | None = None,
        failed: Callable[[Exception], None] | None = None,
    ) -> None:
        def job() -> None:
            try:
                result = work()
            except Exception as error:
                log.exception("Background work failed")
                if failed:
                    self._deliver.emit(partial(failed, error))
            else:
                if done:
                    self._deliver.emit(partial(done, result))

        self._pool.start(_Job(job))

    def report(self, callback: Callable[[], None]) -> None:
        """Call back in the window thread. For use inside of running work."""
        self._deliver.emit(callback)

    def finish(self) -> None:
        """Drop waiting work and let running work end."""
        self.closed = True
        self._pool.clear()
        self._pool.waitForDone()
