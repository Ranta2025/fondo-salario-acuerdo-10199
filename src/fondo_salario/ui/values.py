"""Conversion between what is typed in the forms and the values of the program."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation

from fondo_salario.domain.models import Area
from fondo_salario.domain.scales import to_roman
from fondo_salario.ui.controller import parse_amount, parse_money

ROMANS = [to_roman(n) for n in range(1, 26)]

# Contribution grades of the regulation («Rafelito 3»); grade 1 (not in its table) means no bonus.
CONTRIBUTION_NAMES = {5: "Excepcional", 4: "Bueno", 3: "Satisfactorio", 2: "Regular", 1: "Sin bonificación"}


def contribution_label(grade: int) -> str:
    name = CONTRIBUTION_NAMES.get(grade)
    return f"{grade} - {name}" if name else str(grade)


CONTRIBUTION_CHOICES = [contribution_label(g) for g in (5, 4, 3, 2, 1)]


def contribution_from_text(text: str) -> int:
    return int(str(text).strip().split()[0])


def parse_int(text: str, label: str, low: int, high: int) -> int:
    try:
        number = int(str(text).strip())
    except ValueError:
        raise ValueError(f"«{label}» debe ser un número entero.") from None
    if not low <= number <= high:
        raise ValueError(f"«{label}» debe estar entre {low} y {high}.")
    return number


def parse_money_field(text: str, label: str) -> Decimal:
    try:
        return parse_amount(str(text))
    except ValueError as error:
        raise ValueError(f"«{label}» {error}.") from None


def parse_weight(text: str, label: str) -> Decimal:
    """Weight of an indicator, between 0 and 1; here «0,250» can only be decimals."""
    try:
        value = parse_money(str(text))
    except InvalidOperation:
        raise ValueError(f"«{label}» debe ser un número, por ejemplo 0.25.") from None
    if not value.is_finite() or not 0 <= value <= 1:
        raise ValueError(f"«{label}» debe estar entre 0 y 1, por ejemplo 0.25.")
    return value


def bands_to_text(bands) -> str:
    return ", ".join(f"{lower}:{score}" for lower, score in bands)


def parse_bands(text: str, label: str):
    try:
        pairs = [tuple(int(x) for x in part.split(":")) for part in text.split(",") if part.strip()]
        if not pairs or any(len(p) != 2 for p in pairs):
            raise ValueError
    except ValueError:
        raise ValueError(f"«{label}» debe tener el formato  1:1, 6:2, 11:3 …") from None
    pairs.sort()
    if any(not 1 <= score <= 5 for _, score in pairs):
        raise ValueError(f"En «{label}» las notas deben estar entre 1 y 5.")
    starts = [start for start, _ in pairs]
    if starts[0] < 0 or len(set(starts)) != len(starts):
        raise ValueError(f"En «{label}» cada tramo debe empezar en un número distinto, sin negativos.")
    return tuple(pairs)


def required_text(key: str, label: str) -> Callable[[dict], str]:
    def build(values: dict) -> str:
        text = values[key].strip()
        if not text:
            raise ValueError(f"«{label}» es obligatorio.")
        return text

    return build


def area_choices(areas: list[Area]) -> dict[str, int]:
    """Area id by the text shown in the lists; old projects can hold two areas with the same name."""
    choices: dict[str, int] = {}
    for area in areas:
        label, number = area.name, 2
        while label in choices:
            label, number = f"{area.name} ({number})", number + 1
        choices[label] = area.id
    return choices
