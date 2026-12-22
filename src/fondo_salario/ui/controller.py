"""Application logic behind the screens; no tkinter imports so it is testable without a display."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fondo_salario.domain.calculation import CalculationResult, calculate
from fondo_salario.domain.models import Area, Position, Settings, Worker
from fondo_salario.domain.money import parse_amount_text, to_cents
from fondo_salario.export.diagnostic import Diagnostic, build_diagnostic, write_diagnostic
from fondo_salario.importers.table import (
    StructurePlan,
    WorkersPlan,
    key,
    plan_structure,
    plan_workers,
    read_structure,
    read_workers,
    write_template,
)
from fondo_salario.persistence.sqlite_repo import Project, ProjectStore


def coefficient_sums(result: CalculationResult) -> dict[int, Decimal]:
    """Sum of the individual coefficients of every worker, by area id."""
    sums: dict[int, Decimal] = {}
    for r in result.workers:
        sums[r.worker.area_id] = sums.get(r.worker.area_id, Decimal(0)) + r.coefficient
    return sums


def amount_sums(result: CalculationResult) -> dict[int, Decimal]:
    """Sum of the amounts the workers collect, by area id."""
    sums: dict[int, Decimal] = {}
    for r in result.workers:
        sums[r.worker.area_id] = sums.get(r.worker.area_id, Decimal(0)) + r.amount
    return sums


@dataclass
class ImportSummary:
    """What an import added; existing records are never changed."""

    workers_added: int = 0
    areas_added: int = 0
    positions_added: int = 0
    unchanged: int = 0  # records of the file that were already stored
    skipped: list[str] = field(default_factory=list)  # rows that could not be used, with the reason


UNDO_LIMIT = 30


class Controller:
    """The open project. Every action is saved whole (or not at all) and can be undone."""

    def __init__(self, store: ProjectStore):
        self._store = store
        self.project: Project = store.load()
        self._undo: list[tuple[str, Project]] = []
        self._calculated: tuple[Project, CalculationResult] | None = None

    @property
    def dirty(self) -> bool:
        return self._store.dirty

    def save(self) -> None:
        self._store.save()

    def discard(self) -> None:
        self._store.discard()
        self._undo.clear()
        self.refresh()

    def refresh(self) -> Project:
        self.project = self._store.load()
        return self.project

    def position(self, position_id: int) -> Position:
        return next(p for p in self.project.positions if p.id == position_id)

    def worker(self, worker_id: int) -> Worker:
        return next(w for w in self.project.workers if w.id == worker_id)

    def calculation(self) -> CalculationResult:
        """The distribution for the current data; computed again only after a change."""
        p = self.project
        if self._calculated is None or self._calculated[0] is not p:
            self._calculated = (p, calculate(p.settings, p.areas, p.positions, p.workers))
        return self._calculated[1]

    # -- undo -----------------------------------------------------------------------------
    @contextmanager
    def _action(self, label: str) -> Iterator[None]:
        """One action of the user: saved as a whole and added to the list of what can be undone."""
        before = self.project
        try:
            with self._store.transaction():
                yield
        finally:
            self.refresh()
        if self.project != before:
            self._undo = [*self._undo, (label, before)][-UNDO_LIMIT:]

    @property
    def undo_label(self) -> str | None:
        """What «Deshacer» would undo, or None when there is nothing to undo."""
        return self._undo[-1][0] if self._undo else None

    def undo(self) -> str | None:
        if not self._undo:
            return None
        label, before = self._undo[-1]
        self._store.restore(before)
        self._undo.pop()
        self.refresh()
        return label

    def replace_project(self, project: Project, label: str) -> None:
        """Put the content of another project (a safety copy) in this one."""
        with self._action(label):
            self._store.restore(project)

    # -- settings / areas / positions / workers -------------------------------------------
    def save_settings(self, settings: Settings) -> None:
        old = self.project.settings
        with self._action("cambiar los parámetros"):
            self._store.save_settings(settings)
            if settings.default_days != old.default_days:
                # Workers still at the old default follow the new months × expected days;
                # days edited by hand (different from the old default) stay as they are.
                for worker in self.project.workers:
                    if worker.days_worked == old.default_days:
                        self._store.update_worker(replace(worker, days_worked=settings.default_days))

    def _check_area_name(self, name: str, area_id: int = 0) -> None:
        """Workers are assigned and imported by the name of their area, so it cannot be repeated."""
        for area in self.project.areas:
            if area.id != area_id and key(area.name) == key(name):
                raise ValueError(f"Ya existe un área llamada «{area.name}».")

    def add_area(self, name: str) -> Area:
        self._check_area_name(name)
        with self._action("agregar el área"):
            return self._store.add_area(name)

    def rename_area(self, area_id: int, name: str) -> None:
        self._check_area_name(name, area_id)
        with self._action("renombrar el área"):
            self._store.rename_area(area_id, name)

    def delete_area(self, area_id: int) -> None:
        with self._action("eliminar el área"):
            self._store.delete_area(area_id)

    def add_position(self, position: Position) -> Position:
        with self._action("agregar el cargo"):
            return self._store.add_position(position)

    def update_position(self, position: Position) -> None:
        with self._action("editar el cargo"):
            self._store.update_position(position)

    def delete_position(self, position_id: int) -> None:
        with self._action("eliminar el cargo"):
            self._store.delete_position(position_id)

    def add_worker(self, worker: Worker) -> Worker:
        with self._action("agregar el trabajador"):
            return self._store.add_worker(worker)

    def update_worker(self, worker: Worker) -> None:
        with self._action("editar el trabajador"):
            self._store.update_worker(worker)

    def set_eligible(self, worker_ids: list[int], eligible: bool) -> None:
        """Give or take away the right to collect for several workers at once."""
        wanted = set(worker_ids)
        with self._action("dar derecho a cobro" if eligible else "quitar derecho a cobro"):
            for worker in self.project.workers:
                if worker.id in wanted and worker.eligible != eligible:
                    self._store.update_worker(replace(worker, eligible=eligible))

    def delete_workers(self, worker_ids: list[int]) -> None:
        with self._action("eliminar trabajadores" if len(worker_ids) > 1 else "eliminar el trabajador"):
            for worker_id in worker_ids:
                self._store.delete_worker(worker_id)

    def delete_worker(self, worker_id: int) -> None:
        self.delete_workers([worker_id])

    def clear_workers(self) -> int:
        """Delete every worker (areas, positions and parameters stay). Returns how many were deleted."""
        project = self.project
        with self._action("vaciar los trabajadores"):
            self._store.restore(replace(project, workers=[]))
        return len(project.workers)

    def clear_structure(self) -> tuple[int, int, int]:
        """Delete every worker, position and area (the parameters stay): (workers, positions, areas)."""
        project = self.project
        with self._action("vaciar todo"):
            self._store.restore(replace(project, areas=[], positions=[], workers=[]))
        return len(project.workers), len(project.positions), len(project.areas)

    # -- imports (fixed structure, add-only) -------------------------------------------------
    def plan_workers_import(self, path: str | Path) -> WorkersPlan:
        """What importing this file would add. Raises ImportFormatError when the structure is wrong."""
        p = self.project
        return plan_workers(read_workers(path, default_days=p.settings.default_days), p.areas, p.workers)

    def plan_structure_import(self, path: str | Path) -> StructurePlan:
        p = self.project
        return plan_structure(read_structure(path), p.areas, p.positions)

    def apply_workers_import(self, plan: WorkersPlan) -> ImportSummary:
        """Add the new workers (without the right to collect unless the file says so)."""
        areas = {key(a.name): a.id for a in self.project.areas}
        with self._action("importar trabajadores"):
            for row in plan.new:
                self._store.add_worker(
                    Worker(
                        id=0,
                        full_name=row.name,
                        national_id=row.national_id,
                        area_id=areas[key(row.area)],
                        position_name=row.position,
                        salary_group=row.salary_group,
                        seniority_years=row.seniority_years,
                        days_worked=row.days_worked,
                        contribution=row.contribution,
                        eligible=row.eligible,
                    )
                )
        return ImportSummary(
            workers_added=len(plan.new), unchanged=plan.unchanged, skipped=list(plan.skipped)
        )

    def apply_structure_import(self, plan: StructurePlan) -> ImportSummary:
        """Add the new areas and positions."""
        areas = {key(a.name): a.id for a in self.project.areas}
        with self._action("importar áreas y cargos"):
            for name in plan.new_areas:
                areas[key(name)] = self._store.add_area(name).id
            for row in plan.new_positions:
                self._store.add_position(
                    Position(
                        0,
                        areas[key(row.area)],
                        row.position,
                        row.approved,
                        row.vacant,
                        row.temp_vacant,
                        row.salary,
                        row.months_unexecuted,
                        row.distribute,
                    )
                )
        return ImportSummary(
            areas_added=len(plan.new_areas),
            positions_added=len(plan.new_positions),
            unchanged=plan.unchanged,
            skipped=list(plan.skipped),
        )

    def save_template(self, path: str | Path) -> None:
        write_template(path)

    # -- export -------------------------------------------------------------------------
    def diagnostic(self, on: date | None = None) -> Diagnostic:
        """Data of the «Diagnóstico» document for the current project."""
        return build_diagnostic(self.project.settings.total_amount, self.calculation(), on or date.today())

    def export_diagnostic(self, path: str | Path, on: date | None = None) -> None:
        write_diagnostic(path, self.diagnostic(on))

    def export(self, path: str | Path) -> None:
        from fondo_salario.export.excel_report import export_report  # openpyxl is slow to load: only here

        export_report(path, self.project.settings, self.calculation())


def parse_amount(text: str) -> Decimal:
    """Amount of money typed in a form, in whole cents; ValueError when it is not a positive amount."""
    try:
        amount = parse_amount_text(text)
    except InvalidOperation:
        raise ValueError("debe ser un número, por ejemplo 15000.50") from None
    if amount < 0:
        raise ValueError("no puede ser negativo")
    return to_cents(amount)


def parse_money(text: str) -> Decimal:
    """Accept '1 234,56', '1,234.56' and '1234.56'."""
    cleaned = text.strip().replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = (
            cleaned.replace(",", "")
            if cleaned.rfind(".") > cleaned.rfind(",")
            else cleaned.replace(".", "").replace(",", ".")
        )
    else:
        cleaned = cleaned.replace(",", ".")
    return Decimal(cleaned)


def resolve_distribute(text: str, total_vacancies: int) -> int | None:
    """Blank or equal to the total means «all vacancies» (stored as None)."""
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        number = int(cleaned)
    except ValueError:
        raise ValueError("«Vacantes a distribuir» debe ser un número entero.") from None
    if number < 0:
        raise ValueError("«Vacantes a distribuir» no puede ser negativo.")
    if number > total_vacancies:
        raise ValueError(
            f"«Vacantes a distribuir» no puede ser mayor que las vacantes que hay ({total_vacancies})."
        )
    return None if number == total_vacancies else number
