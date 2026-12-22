"""Things asked from the operating system: open a file, sharp text, a single open window."""

from __future__ import annotations

import errno
import os
import subprocess
import sys
from pathlib import Path

WINDOWS = sys.platform.startswith("win")


def open_file(path: str | Path) -> bool:
    """Open a file with its usual program (Excel, Word, the PDF reader). False if it could not be asked."""
    try:
        if WINDOWS:
            os.startfile(str(path))  # noqa: S606
        else:
            command = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.Popen([command, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def prepare_windows() -> None:
    """Before the first window: sharp text on scaled screens and the program's own taskbar icon."""
    if not WINDOWS:
        return
    import ctypes

    for call in (
        lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),
        lambda: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Ranta.FondoSalario"),
    ):
        try:
            call()
        except (AttributeError, OSError):
            pass


class SingleInstance:
    """Two open windows would overwrite each other's work: the second only shows the first one."""

    def __init__(self, folder: Path):
        self._folder = folder
        self._file = None

    def acquire(self) -> bool:
        """True when this is the only open program (also when it cannot be known)."""
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            file = open(self._folder / "abierto.lock", "a+")  # noqa: SIM115 - kept open on purpose
        except OSError:
            return True
        try:
            if WINDOWS:
                import msvcrt

                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            file.close()
            # any other error means that this folder cannot lock files: better two windows than none
            return error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK)
        self._file = file
        return True

    def release(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def remember_window(self, handle: str) -> None:
        try:
            (self._folder / "ventana.txt").write_text(handle, encoding="ascii")
        except OSError:
            pass

    def show_the_open_one(self) -> bool:
        """Bring the window that is already open to the front (Windows only)."""
        if not WINDOWS:
            return False
        import ctypes

        try:
            handle = int((self._folder / "ventana.txt").read_text(encoding="ascii"), 16)
            user = ctypes.windll.user32
            window = ctypes.c_void_p(handle)
            if not user.IsWindow(window):
                return False
            if user.IsIconic(window):
                user.ShowWindow(window, 9)  # SW_RESTORE
            return bool(user.SetForegroundWindow(window))
        except (OSError, ValueError):
            return False
