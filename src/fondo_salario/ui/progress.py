"""How far the work is: what is ready in each step and what is still missing."""

from __future__ import annotations

from dataclasses import dataclass

from fondo_salario.domain.calculation import CalculationResult
from fondo_salario.persistence.sqlite_repo import Project


@dataclass(frozen=True)
class Step:
    done: bool
    text: str


def _count(number: int, one: str, many: str) -> str:
    return f"{number:,} {one if number == 1 else many}"


def project_steps(project: Project, result: CalculationResult) -> list[Step]:
    """One line for each of the four steps."""
    total = project.settings.total_amount
    if total <= 0:
        amount = Step(False, "Falta escribir el monto real a distribuir.")
    elif project.settings.weights_sum != 1:
        amount = Step(False, f"Los pesos suman {project.settings.weights_sum}; deben sumar 1.00.")
    else:
        amount = Step(True, f"Se van a repartir {total:,.2f}.")

    vacancies = sum(p.to_distribute for p in project.positions)
    areas = _count(len(project.areas), "área", "áreas")
    positions = _count(len(project.positions), "cargo", "cargos")
    if not project.areas:
        structure = Step(False, "Falta agregar las áreas y sus cargos.")
    elif result.total_unexecuted <= 0:
        structure = Step(False, f"{areas} y {positions}. Falta indicar plazas vacantes con salario y meses.")
    else:
        places = _count(vacancies, "vacante", "vacantes")
        structure = Step(True, f"{areas}, {positions} y {places} a distribuir.")

    entitled = sum(1 for w in project.workers if w.eligible)
    workers = _count(len(project.workers), "trabajador", "trabajadores")
    if not project.workers:
        people = Step(False, "Falta agregar los trabajadores.")
    elif not entitled:
        people = Step(False, f"{workers}. Falta marcar quiénes tienen derecho a cobro.")
    else:
        people = Step(True, f"{workers}; {entitled:,} con derecho a cobro.")

    if total > 0 and result.distributed == total:
        verdict = Step(True, "Todo cuadra. Ya puede exportar el informe.")
    elif total > 0 and result.distributed > 0:
        verdict = Step(False, f"Quedan {total - result.distributed:,.2f} sin repartir. Vea el paso 4.")
    else:
        verdict = Step(False, "Se podrá revisar cuando los pasos anteriores estén listos.")
    return [amount, structure, people, verdict]
