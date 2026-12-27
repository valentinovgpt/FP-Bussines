"""Cross-platform process lock for a single FunPay/Telegram worker.

Running two workers against one Telegram bot causes polling conflicts and can
lead to duplicate delivery attempts. The lock is advisory at the OS level and
works on both POSIX hosts and Windows.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TextIO


class InstanceAlreadyRunning(RuntimeError):
    """Raised when another worker owns the service lock."""


class InstanceLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._file: TextIO | None = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        file = self.path.open("a+", encoding="utf-8")
        try:
            if os.name == "nt":
                import msvcrt

                file.seek(0)
                file.write("0")
                file.flush()
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError) as error:
            file.close()
            raise InstanceAlreadyRunning(
                f"Другой экземпляр уже использует блокировку {self.path}"
            ) from error
        file.seek(0)
        file.truncate()
        file.write(str(os.getpid()))
        file.flush()
        self._file = file

    def release(self) -> None:
        file = self._file
        self._file = None
        if file is None:
            return
        try:
            if os.name == "nt":
                import msvcrt

                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(file.fileno(), fcntl.LOCK_UN)
        finally:
            file.close()

    def __enter__(self) -> "InstanceLock":
        self.acquire()
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        self.release()
