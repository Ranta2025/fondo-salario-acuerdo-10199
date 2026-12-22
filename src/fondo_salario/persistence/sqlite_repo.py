"""SQLite storage: one project = one `.fsal` file."""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

from fondo_salario.domain.models import Area, Position, Settings, Worker

SCHEMA_VERSION = 3

# Defaults before the «Rafelito 3» regulation; projects still using them are upgraded in the v3 migration.
_OLD_WEIGHTS = {
    "weight_time": Decimal("0.40"),
    "weight_responsibility": Decimal("0.25"),
    "weight_seniority": Decimal("0.15"),
    "weight_contribution": Decimal("0.20"),
}
_OLD_SENIORITY_BANDS = [[0, 1], [8, 2], [15, 3], [22, 4], [29, 5]]

SCHEMA = """
CREATE TABLE settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    total_amount TEXT NOT NULL,
    months_paid INTEGER NOT NULL,
    expected_days_per_month INTEGER NOT NULL,
    weight_time TEXT NOT NULL,
    weight_responsibility TEXT NOT NULL,
    weight_seniority TEXT NOT NULL,
    weight_contribution TEXT NOT NULL,
    responsibility_bands TEXT NOT NULL,
    seniority_bands TEXT NOT NULL
);
CREATE TABLE areas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL
);
CREATE TABLE positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id INTEGER NOT NULL REFERENCES areas(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    approved INTEGER NOT NULL,
    vacant INTEGER NOT NULL,
    temp_vacant INTEGER NOT NULL,
    salary TEXT NOT NULL,
    months_unexecuted INTEGER NOT NULL,
    distribute INTEGER
);
CREATE TABLE workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    national_id TEXT NOT NULL,
    area_id INTEGER NOT NULL REFERENCES areas(id),
    position_name TEXT NOT NULL,
    salary_group INTEGER NOT NULL,
    seniority_years INTEGER NOT NULL,
    days_worked INTEGER NOT NULL,
    contribution INTEGER NOT NULL,
    eligible INTEGER NOT NULL
);
"""


class NotAProjectError(ValueError):
    """The file is damaged or belongs to another program."""


class AreaInUseError(Exception):
    """The area still has workers assigned."""


@dataclass(frozen=True)
class Project:
    settings: Settings
    areas: list[Area]
    positions: list[Position]
    workers: list[Worker]


NOT_A_PROJECT = "El archivo no es un proyecto de este programa o está dañado."
_TABLES = {"settings", "areas", "positions", "workers"}


class ProjectStore:
    def __init__(self, path: str | Path, autosave: bool = True):
        self.path = Path(path)
        self._autosave = autosave
        self._dirty = False
        self._grouping = False
        self._conn = sqlite3.connect(str(path))
        try:
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._prepare()
        except BaseException as error:
            self._conn.close()  # Windows cannot move or delete a file that stays open
            if type(error) is sqlite3.DatabaseError:  # not its subclasses: a locked file is not a damaged one
                raise NotAProjectError(NOT_A_PROJECT) from error
            raise

    def _prepare(self) -> None:
        """Create a new project, upgrade an old one, and refuse anything else without changing it."""
        version = self.schema_version
        tables = {
            row[0]
            for row in self._conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if version > SCHEMA_VERSION:
            raise ValueError("Este proyecto se creó con una versión más nueva del programa. Actualícelo.")
        if version == 0:
            unfinished = tables <= _TABLES and not any(
                self._conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in tables
            )
            if not unfinished:
                raise NotAProjectError(NOT_A_PROJECT)
            with self._atomic():
                for table in ("workers", "positions", "areas", "settings"):
                    self._conn.execute(f"DROP TABLE IF EXISTS {table}")
                for statement in SCHEMA.split(";"):
                    self._conn.execute(statement)
                self._write_settings(Settings(total_amount=Decimal("0")))
                self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        elif not _TABLES <= tables:
            raise NotAProjectError(NOT_A_PROJECT)
        elif version < SCHEMA_VERSION:
            with self._atomic():
                self._migrate(version)

    @contextmanager
    def _atomic(self) -> Iterator[None]:
        self._conn.execute("BEGIN")
        try:
            yield
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise

    def _migrate(self, version: int) -> None:
        if version < 2:
            self._conn.execute("ALTER TABLE positions ADD COLUMN distribute INTEGER")
        if version < 3:
            self._upgrade_old_default_settings()
        self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def _upgrade_old_default_settings(self) -> None:
        """Move settings that still hold the previous defaults to the new regulation's values.

        Weights are replaced together and only if all four are the old defaults; the seniority scale is
        replaced only if it is the old default. Anything the user customized is left untouched.
        """
        row = self._conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        if row is None:
            return
        defaults = Settings(total_amount=Decimal("0"))
        if all(Decimal(row[name]) == value for name, value in _OLD_WEIGHTS.items()):
            self._conn.execute(
                "UPDATE settings SET weight_time=?, weight_responsibility=?, weight_seniority=?,"
                " weight_contribution=? WHERE id = 1",
                (
                    str(defaults.weight_time),
                    str(defaults.weight_responsibility),
                    str(defaults.weight_seniority),
                    str(defaults.weight_contribution),
                ),
            )
        if json.loads(row["seniority_bands"]) == _OLD_SENIORITY_BANDS:
            self._conn.execute(
                "UPDATE settings SET seniority_bands=? WHERE id = 1",
                (json.dumps(defaults.seniority_bands),),
            )

    # -- lifecycle ---------------------------------------------------------
    @property
    def schema_version(self) -> int:
        return self._conn.execute("PRAGMA user_version").fetchone()[0]

    def backup_to(self, path: str | Path) -> None:
        """Save pending changes and write a consistent copy of the whole project to `path`.

        The copy is written next to its destination and then renamed, so an interrupted copy (a memory stick
        taken out too early) never replaces a good one.
        """
        path = Path(path)
        if path.exists() and os.path.samefile(path, self.path):
            raise ValueError("La copia no puede ir en el mismo archivo del proyecto; elija otro nombre.")
        if self._dirty:
            self.save()  # SQLite cannot back up from a connection with an open write transaction
        partial = path.with_name(path.name + ".parte")
        partial.unlink(missing_ok=True)
        try:
            destination = sqlite3.connect(str(partial))
            try:
                self._conn.backup(destination)
            finally:
                destination.close()
            os.replace(partial, path)
        finally:
            partial.unlink(missing_ok=True)

    @property
    def dirty(self) -> bool:
        """True when there are changes that were not saved yet (only with autosave=False)."""
        return self._dirty

    def save(self) -> None:
        self._conn.commit()
        self._dirty = False

    def discard(self) -> None:
        self._conn.rollback()
        self._dirty = False

    def _changed(self) -> None:
        if self._grouping:
            return  # `transaction` saves the whole group at the end
        if not self._autosave:
            self._dirty = True
            return
        try:
            self._conn.commit()
        except BaseException:
            self._conn.rollback()  # never leave half a change waiting for the next save
            raise

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Group several changes: all of them are saved together, or none if something fails."""
        if self._grouping:
            yield
            return
        if not self._conn.in_transaction:
            self._conn.execute("BEGIN")
        self._conn.execute("SAVEPOINT change_group")
        before = self._conn.total_changes
        self._grouping = True
        try:
            yield
        except BaseException:
            self._grouping = False
            if not self._conn.in_transaction:  # SQLite already undid everything (full disk, lost drive)
                self._dirty = False
                raise
            self._conn.execute("ROLLBACK TO change_group")
            self._conn.execute("RELEASE change_group")
            if not self._dirty:
                self._conn.rollback()
            raise
        self._grouping = False
        self._conn.execute("RELEASE change_group")
        if self._conn.total_changes != before:
            self._changed()
        elif not self._dirty:
            self._conn.rollback()  # nothing was written: only end the transaction

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> ProjectStore:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- reads -------------------------------------------------------------
    def load(self) -> Project:
        c = self._conn
        s = c.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        settings = Settings(
            total_amount=Decimal(s["total_amount"]),
            months_paid=s["months_paid"],
            expected_days_per_month=s["expected_days_per_month"],
            weight_time=Decimal(s["weight_time"]),
            weight_responsibility=Decimal(s["weight_responsibility"]),
            weight_seniority=Decimal(s["weight_seniority"]),
            weight_contribution=Decimal(s["weight_contribution"]),
            responsibility_bands=_bands(s["responsibility_bands"]),
            seniority_bands=_bands(s["seniority_bands"]),
        )
        areas = [
            Area(r["id"], r["name"], r["sort_order"])
            for r in c.execute("SELECT * FROM areas ORDER BY sort_order, id")
        ]
        positions = [
            Position(
                r["id"],
                r["area_id"],
                r["name"],
                r["approved"],
                r["vacant"],
                r["temp_vacant"],
                Decimal(r["salary"]),
                r["months_unexecuted"],
                r["distribute"],
            )
            for r in c.execute("SELECT * FROM positions ORDER BY id")
        ]
        workers = [
            Worker(
                id=r["id"],
                full_name=r["full_name"],
                national_id=r["national_id"],
                area_id=r["area_id"],
                position_name=r["position_name"],
                salary_group=r["salary_group"],
                seniority_years=r["seniority_years"],
                days_worked=r["days_worked"],
                contribution=r["contribution"],
                eligible=bool(r["eligible"]),
            )
            for r in c.execute("SELECT * FROM workers ORDER BY id")
        ]
        return Project(settings, areas, positions, workers)

    def restore(self, project: Project) -> None:
        """Replace everything stored with `project`, keeping its ids."""
        with self.transaction():
            for table in ("workers", "positions", "areas"):
                self._conn.execute(f"DELETE FROM {table}")
            self._write_settings(project.settings)
            self._conn.executemany(
                "INSERT INTO areas (id, name, sort_order) VALUES (?,?,?)",
                [(a.id, a.name, a.order) for a in project.areas],
            )
            self._conn.executemany(
                "INSERT INTO positions (area_id, name, approved, vacant, temp_vacant, salary,"
                " months_unexecuted, distribute, id) VALUES (?,?,?,?,?,?,?,?,?)",
                [(*_position_values(p), p.id) for p in project.positions],
            )
            self._conn.executemany(
                "INSERT INTO workers (full_name, national_id, area_id, position_name, salary_group,"
                " seniority_years, days_worked, contribution, eligible, id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(*_worker_values(w), w.id) for w in project.workers],
            )

    # -- settings ----------------------------------------------------------
    def save_settings(self, settings: Settings) -> None:
        self._write_settings(settings)
        self._changed()

    def _write_settings(self, s: Settings) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO settings VALUES (1,?,?,?,?,?,?,?,?,?)",
            (
                str(s.total_amount),
                s.months_paid,
                s.expected_days_per_month,
                str(s.weight_time),
                str(s.weight_responsibility),
                str(s.weight_seniority),
                str(s.weight_contribution),
                json.dumps(s.responsibility_bands),
                json.dumps(s.seniority_bands),
            ),
        )

    # -- areas -------------------------------------------------------------
    def add_area(self, name: str) -> Area:
        order = self._conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM areas").fetchone()[0]
        cur = self._conn.execute("INSERT INTO areas (name, sort_order) VALUES (?, ?)", (name, order))
        self._changed()
        return Area(cur.lastrowid, name, order)

    def rename_area(self, area_id: int, name: str) -> None:
        self._conn.execute("UPDATE areas SET name = ? WHERE id = ?", (name, area_id))
        self._changed()

    def delete_area(self, area_id: int) -> None:
        count = self._conn.execute("SELECT COUNT(*) FROM workers WHERE area_id = ?", (area_id,)).fetchone()[0]
        if count:
            raise AreaInUseError(f"the area still has {count} worker(s)")
        self._conn.execute("DELETE FROM areas WHERE id = ?", (area_id,))
        self._changed()

    # -- positions ---------------------------------------------------------
    def add_position(self, p: Position) -> Position:
        cur = self._conn.execute(
            "INSERT INTO positions (area_id, name, approved, vacant, temp_vacant, salary,"
            " months_unexecuted, distribute) VALUES (?,?,?,?,?,?,?,?)",
            _position_values(p),
        )
        self._changed()
        return replace(p, id=cur.lastrowid)

    def update_position(self, p: Position) -> None:
        self._conn.execute(
            "UPDATE positions SET area_id=?, name=?, approved=?, vacant=?, temp_vacant=?, salary=?,"
            " months_unexecuted=?, distribute=? WHERE id=?",
            (*_position_values(p), p.id),
        )
        self._changed()

    def delete_position(self, position_id: int) -> None:
        self._conn.execute("DELETE FROM positions WHERE id = ?", (position_id,))
        self._changed()

    # -- workers -----------------------------------------------------------
    def add_worker(self, w: Worker) -> Worker:
        cur = self._conn.execute(
            "INSERT INTO workers (full_name, national_id, area_id, position_name, salary_group,"
            " seniority_years, days_worked, contribution, eligible) VALUES (?,?,?,?,?,?,?,?,?)",
            _worker_values(w),
        )
        self._changed()
        return replace(w, id=cur.lastrowid)

    def update_worker(self, w: Worker) -> None:
        self._conn.execute(
            "UPDATE workers SET full_name=?, national_id=?, area_id=?, position_name=?, salary_group=?,"
            " seniority_years=?, days_worked=?, contribution=?, eligible=? WHERE id=?",
            (*_worker_values(w), w.id),
        )
        self._changed()

    def delete_worker(self, worker_id: int) -> None:
        self._conn.execute("DELETE FROM workers WHERE id = ?", (worker_id,))
        self._changed()


def _position_values(p: Position) -> tuple:
    return (
        p.area_id,
        p.name,
        p.approved,
        p.vacant,
        p.temp_vacant,
        str(p.salary),
        p.months_unexecuted,
        p.distribute,
    )


def _worker_values(w: Worker) -> tuple:
    return (
        w.full_name,
        w.national_id,
        w.area_id,
        w.position_name,
        w.salary_group,
        w.seniority_years,
        w.days_worked,
        w.contribution,
        int(w.eligible),
    )


def _bands(text: str) -> tuple[tuple[int, int], ...]:
    return tuple((lower, score) for lower, score in json.loads(text))
