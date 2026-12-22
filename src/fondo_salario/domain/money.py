"""Reading of amounts typed by a person, the same way in the forms and in the imports."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
_SPACES_AND_SIGN = re.compile(r"[\s$]")
_THOUSANDS = re.compile(r"[1-9]\d{0,2}([.,])\d{3}(\1\d{3})*")


def to_cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_amount_text(text: str) -> Decimal:
    """Accept «15000», «15,000», «15.000», «1 234,56», «1,234.56» and «$ 500».

    With both separators the last one is the decimal one. A lone separator followed by exactly three digits
    is a thousands separator («15,000» is fifteen thousand). Raises InvalidOperation for anything else.
    """
    cleaned = _SPACES_AND_SIGN.sub("", text)
    if "," in cleaned and "." in cleaned:
        decimal = "," if cleaned.rfind(",") > cleaned.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        cleaned = cleaned.replace(thousands, "").replace(decimal, ".")
    elif _THOUSANDS.fullmatch(cleaned):
        cleaned = re.sub(r"[.,]", "", cleaned)
    else:
        cleaned = cleaned.replace(",", ".")
    if not re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", cleaned):
        raise InvalidOperation(f"not an amount: {text!r}")
    return Decimal(cleaned)
