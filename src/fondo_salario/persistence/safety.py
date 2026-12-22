"""Automatic safety copies: one a day per project, made when it is opened."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date
from pathlib import Path

from fondo_salario.persistence.sqlite_repo import ProjectStore

COPIES_KEPT = 20


def copies_folder(root: Path, project: Path) -> Path:
    """Folder with the copies of one project; two projects with the same file name do not share it."""
    mark = hashlib.sha256(str(project.resolve()).encode("utf-8")).hexdigest()[:6]
    return root / f"{project.stem}-{mark}"


def existing_copies(folder: Path) -> list[Path]:
    """Newest first (the date is in the name)."""
    return sorted(folder.glob("copia *.fsal"), reverse=True) if folder.is_dir() else []


def daily_copy(store: ProjectStore, root: Path, today: date | None = None) -> Path | None:
    """Copy the project as it is now, unless today's copy exists or it is empty. Never raises."""
    try:
        folder = copies_folder(root, store.path)
        target = folder / f"copia {(today or date.today()).isoformat()}.fsal"
        project = store.load()
        if target.exists() or not (project.areas or project.workers):
            return None
        folder.mkdir(parents=True, exist_ok=True)
        store.backup_to(target)
        for old in existing_copies(folder)[COPIES_KEPT:]:
            old.unlink()
        return target
    except (OSError, sqlite3.Error, ValueError):
        return None


def newest_readable_copy(folder: Path) -> Path | None:
    """The newest copy that can really be opened; a damaged one is skipped."""
    for copy in existing_copies(folder):
        try:
            if not copy.stat().st_size:
                continue  # an empty file would be opened as a new project
            with ProjectStore(copy) as store:
                store.load()
            return copy
        except (OSError, sqlite3.Error, ValueError, ArithmeticError, TypeError):
            continue
    return None
