"""Where the program keeps its own files: project, safety copies, preferences and downloads."""

from __future__ import annotations

import os
import sys
from pathlib import Path

DEFAULT_PROJECT_NAME = "fondo-de-salario.fsal"
POINTER_NAME = "proyecto.txt"


def asset_path(name: str) -> Path:
    """File under the package assets; also when PyInstaller bundles them in _MEIPASS."""
    candidates: list[Path] = []
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        candidates.append(Path(bundled) / "fondo_salario" / "assets" / name)
    candidates.append(Path(__file__).resolve().parent / "assets" / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[-1]


def app_data_dir() -> Path:
    """Folder that holds the app's own project and the pointer to the last loaded project."""
    override = os.environ.get("FONDO_SALARIO_DATA_DIR")
    if override:
        return Path(override)
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Roaming") / "FondoSalario"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "fondo-salario"


def updates_dir() -> Path:
    return app_data_dir() / "actualizaciones"


def copies_dir() -> Path:
    return app_data_dir() / "copias"


def default_project_path() -> Path:
    return app_data_dir() / DEFAULT_PROJECT_NAME


def _pointed_project() -> Path | None:
    pointer = app_data_dir() / POINTER_NAME
    try:
        if pointer.is_file():
            text = pointer.read_text(encoding="utf-8").strip()
            return Path(text) if text else None
    except (OSError, UnicodeDecodeError, ValueError):
        pass  # unreadable or corrupt pointer: as if there were none
    return None


def remembered_project() -> Path:
    """The project opened on start: the last one loaded, if it still exists; else the app's own."""
    pointed = _pointed_project()
    try:
        if pointed is not None and pointed.is_file():
            return pointed
    except (OSError, ValueError):
        pass
    return default_project_path()


def missing_project() -> Path | None:
    """The last loaded project when its file is not there now (for example, on an unplugged memory stick)."""
    pointed = _pointed_project()
    return pointed if pointed is not None and remembered_project() != pointed else None


def remember_project(path: str | Path) -> None:
    """Best effort: failing to store the pointer must never stop a project from opening."""
    try:
        data = app_data_dir()
        data.mkdir(parents=True, exist_ok=True)
        (data / POINTER_NAME).write_text(str(Path(path).resolve()), encoding="utf-8")
    except (OSError, ValueError):
        pass


def user_guide() -> Path | None:
    """The PDF guide: next to the packaged program, or in `docs/` when running from the source code."""
    candidates = [
        Path(sys.executable).resolve().parent / "Guia de uso.pdf",
        Path(__file__).resolve().parents[2] / "docs" / "Guia_de_uso.pdf",
    ]
    return next((c for c in candidates if c.is_file()), None)
