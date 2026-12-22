"""Replace the installed program with a downloaded one.

A running Windows program cannot overwrite itself, so the update has two steps: the package is unpacked in
the data folder and *its* executable is started with `--apply-update`; that process waits for the old program
to close, puts the new files in place and opens the program again. The new files are first copied next to the
old ones and then swapped with renames; if anything fails the previous version is put back.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from fondo_salario.update.download import UpdateError

PACKAGE_FOLDER = "FondoSalario"
PROGRAM = "FondoSalario.exe"
BACKUP_NAME = ".version-anterior"
INCOMING_NAME = ".version-nueva"
FINISHED_NAME = ".version-instalada"
RETRY_SECONDS = 0.5
RETRIES = 60  # an antivirus or the closing program can hold a file for a while

BAD_PACKAGE = "El paquete descargado no es válido. Inténtelo de nuevo."


def installed_folder() -> Path | None:
    """Folder of the packaged Windows program; None when it cannot update itself (source code, Linux)."""
    if getattr(sys, "frozen", False) and sys.platform.startswith("win"):
        return Path(sys.executable).resolve().parent
    return None


def can_write(folder: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def unpack(package: Path, destination: Path) -> Path:
    """Extract the verified package and return the program folder inside `destination`."""
    try:
        if destination.exists():
            shutil.rmtree(destination)
        with zipfile.ZipFile(package) as archive:
            for name in archive.namelist():
                parts = re.split(r"[\\/]", name)
                if parts[0] != PACKAGE_FOLDER or ".." in parts or ":" in name:
                    raise UpdateError(BAD_PACKAGE)
            archive.extractall(destination)
    except (zipfile.BadZipFile, EOFError):
        shutil.rmtree(destination, ignore_errors=True)
        raise UpdateError(BAD_PACKAGE) from None
    except OSError:
        shutil.rmtree(destination, ignore_errors=True)
        raise UpdateError(
            "No se pudo preparar la versión nueva. Compruebe que hay espacio en el disco."
        ) from None
    folder = destination / PACKAGE_FOLDER
    if not (folder / PROGRAM).is_file() or not (folder / "_internal").is_dir():
        shutil.rmtree(destination, ignore_errors=True)
        raise UpdateError(BAD_PACKAGE)
    return folder


def start_installer(new_folder: Path, installed: Path, program: str) -> None:
    """Start the new version so that it installs itself when this process ends."""
    command = [str(new_folder / PROGRAM), "--apply-update", str(installed), program, str(os.getpid())]
    _start(command, new_folder)


def start_program(folder: Path, program: str) -> None:
    _start([str(folder / program)], folder)


def _start(command: list[str], folder: Path) -> None:
    # PyInstaller hands its environment down to its children; the new process must begin with its own
    subprocess.Popen(
        command, cwd=folder, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True
    )


def wait_for_exit(pid: int, seconds: float) -> bool:
    """Wait until the process ends; False if it is still running after `seconds`."""
    if sys.platform.startswith("win"):
        import ctypes

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return True
        try:
            return kernel.WaitForSingleObject(handle, int(seconds * 1000)) == 0
        finally:
            kernel.CloseHandle(handle)
    end = time.monotonic() + seconds
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            pass
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)


def _copy(source: Path, target: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, target)
    else:
        shutil.copy2(source, target)


def _retrying(action, *arguments) -> None:
    for attempt in range(RETRIES + 1):
        try:
            action(*arguments)
            return
        except PermissionError:
            if attempt == RETRIES:
                raise
            time.sleep(RETRY_SECONDS)


def _move(source: Path, target: Path) -> None:
    _retrying(os.rename, source, target)


def _delete(path: Path) -> None:
    def delete() -> None:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)

    _retrying(delete)


def _put_back(installed: Path) -> None:
    """Return to their place the files that an unfinished update had set aside."""
    backup, finished = installed / BACKUP_NAME, installed / FINISHED_NAME
    if backup.is_dir():
        if finished.exists():  # that update did finish: only its old files were left to delete
            _delete(backup)
        else:
            for old in backup.iterdir():
                place = installed / old.name
                if place.exists():
                    _delete(place)
                _move(old, place)
            backup.rmdir()
    _delete(finished)


def apply_update(new_folder: Path, installed: Path, program: str) -> None:
    """Put the files of `new_folder` in `installed`. Other files there (projects, reports) are not touched."""
    backup, incoming = installed / BACKUP_NAME, installed / INCOMING_NAME
    finished = installed / FINISHED_NAME
    _put_back(installed)
    if incoming.exists():
        _delete(incoming)
    names = {item.name: (program if item.name == PROGRAM else item.name) for item in new_folder.iterdir()}
    try:
        incoming.mkdir()
        for name, final in names.items():
            _copy(new_folder / name, incoming / final)
        backup.mkdir()
        added = []  # what the previous version did not have
        try:
            for final in names.values():
                if (installed / final).exists():
                    _move(installed / final, backup / final)
                else:
                    added.append(installed / final)
                _move(incoming / final, installed / final)
            # From here on the update is done: a backup that cannot be deleted must never be put back.
            finished.touch()
        except BaseException:
            _put_back(installed)  # first of all, the previous version
            for path in added:
                _delete(path)
            raise
    finally:
        shutil.rmtree(incoming, ignore_errors=True)
    shutil.rmtree(backup, ignore_errors=True)
    if not backup.exists():
        try:
            finished.unlink()
        except OSError:
            pass  # the next update removes it
