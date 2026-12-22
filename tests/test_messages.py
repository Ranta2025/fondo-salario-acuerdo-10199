from decimal import Decimal as D

from fondo_salario.domain.calculation import calculate
from fondo_salario.domain.models import Area, Position, Settings, Worker
from fondo_salario.messages import describe


def _messages(areas, positions, workers):
    return [describe(i) for i in calculate(Settings(D(100)), areas, positions, workers).issues]


def test_an_area_without_money_says_how_many_workers_it_has():
    text = "\n".join(
        _messages(
            [Area(1, "Uno"), Area(2, "Dos")],
            [Position(1, 1, "Jefe", 2, 1, 0, D(100), 3)],
            [Worker(1, "Ana", "", 2, 5, 1, 72, 4), Worker(2, "Beto", "", 2, 5, 1, 72, 4)],
        )
    )
    assert "sus 2 trabajadores cobran 0.00" in text and "revise sus datos" not in text


def test_an_area_with_nobody_to_pay_says_how_much_money_is_left():
    (text,) = _messages([Area(1, "Uno")], [Position(1, 1, "Jefe", 2, 1, 0, D(100), 3)], [])
    assert "Uno" in text and "100.00" in text and "derecho a cobro" in text
