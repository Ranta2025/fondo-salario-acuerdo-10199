"""Spanish, user-facing text for calculation issues."""

from __future__ import annotations

from fondo_salario.domain.calculation import Issue

_TEMPLATES = {
    "weights_sum": "Los pesos de los indicadores suman {subject}; deben sumar 1.",
    "no_total": "Falta escribir el monto real a distribuir (Paso 1: Parámetros); sin él todos cobran 0.00.",
    "area_without_money": (
        "Área {subject}: no tiene vacantes a distribuir, por eso sus {detail} trabajadores cobran 0.00."
    ),
    "no_eligible": (
        "Ningún trabajador tiene derecho a cobro todavía: márquelos en el Paso 3 (Trabajadores)."
    ),
    "no_bonus": "Trabajador {subject}: contribución 1 (sin bonificación); cobra 0.00.",
    "no_unexecuted": "No hay fondo de salario no ejecutado para distribuir.",
    "distribute_exceeds": (
        "Cargo {subject}: las vacantes a distribuir superan las que hay; se usan solo las vacantes que hay."
    ),
    "invalid_worker": (
        "Datos no válidos en el trabajador {subject}: {detail}; se le asigna 0.00 hasta corregirlo."
    ),
    "undistributed": (
        "Área {subject}: tiene {detail} asignados pero ningún trabajador con derecho a cobro; "
        "ese dinero queda sin repartir."
    ),
}


_DETAILS = {
    "unknown_area": "no tiene un área válida",
    "salary_group": "falta el grupo salarial",
    "negative": "tiene valores negativos",
    "contribution": "la contribución debe estar entre 1 y 5",
}


def describe(issue: Issue) -> str:
    template = _TEMPLATES.get(issue.code)
    if template is None:
        return issue.message
    detail = _DETAILS.get(issue.detail, issue.detail or "revise sus datos")
    return template.format(subject=issue.subject, detail=detail)


def describe_observations(issues: list[Issue]) -> list[str]:
    """Observations block of «Resultados», shared with the Excel «Totales» sheet."""
    return [f"⚠ {describe(i)}" for i in issues] or ["Sin observaciones: los cálculos cuadran."]
