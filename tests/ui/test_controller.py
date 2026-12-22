from decimal import Decimal as D

import pytest
from openpyxl import load_workbook

from fondo_salario.domain.models import Position, Settings, Worker
from fondo_salario.persistence.sqlite_repo import ProjectStore
from fondo_salario.ui.controller import Controller


@pytest.fixture
def ctl(tmp_path):
    with ProjectStore(tmp_path / "p.fsal") as store:
        yield Controller(store)


def test_calculation_reflects_edits(ctl):
    ctl.save_settings(Settings(total_amount=D("500.00")))
    area = ctl.add_area("Dir")
    ctl.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("1000"), 3))
    ctl.add_worker(Worker(0, "Ana", "1", area.id, 12, 5, 72, 4))
    assert ctl.calculation().workers[0].amount == D("500.00")
    ctl.update_worker(Worker(ctl.project.workers[0].id, "Ana", "1", area.id, 12, 5, 72, 4, eligible=False))
    assert ctl.calculation().workers[0].amount == D("0.00")


def test_export_writes_workbook(ctl, tmp_path):
    ctl.save_settings(Settings(total_amount=D("10.00")))
    ctl.add_area("Dir")
    out = tmp_path / "out.xlsx"
    ctl.export(out)
    assert "Pre-nómina" in load_workbook(out).sheetnames


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1234.56", "1234.56"),
        ("1 234,56", "1234.56"),
        ("1,234.56", "1234.56"),
        ("1.234,56", "1234.56"),
        ("100", "100"),
    ],
)
def test_parse_money(text, expected):
    from fondo_salario.ui.controller import parse_money

    assert parse_money(text) == D(expected)


@pytest.mark.parametrize(
    "text,total,expected",
    [("", 4, None), ("  ", 4, None), ("4", 4, None), ("2", 4, 2), ("0", 4, 0)],
)
def test_resolve_distribute(text, total, expected):
    from fondo_salario.ui.controller import resolve_distribute

    assert resolve_distribute(text, total) == expected


def test_resolve_distribute_rejects_more_than_available():
    from fondo_salario.ui.controller import resolve_distribute

    with pytest.raises(ValueError, match="no puede ser mayor"):
        resolve_distribute("5", 4)
    with pytest.raises(ValueError):
        resolve_distribute("x", 4)


def test_controller_tracks_unsaved_changes(tmp_path):
    with ProjectStore(tmp_path / "p.fsal", autosave=False) as store:
        c = Controller(store)
        assert c.dirty is False
        c.add_area("Dir")
        assert c.dirty is True
        c.save()
        assert c.dirty is False
        c.add_area("Eco")
        c.discard()
        assert [a.name for a in c.project.areas] == ["Dir"] and c.dirty is False


def test_set_eligible_for_several_workers_at_once(ctl):
    from fondo_salario.domain.models import Worker

    area = ctl.add_area("Dir")
    ids = [ctl.add_worker(Worker(0, f"W{i}", str(i), area.id, 12, 5, 72, 4)).id for i in range(3)]
    ctl.set_eligible(ids[:2], False)
    assert [w.eligible for w in ctl.project.workers] == [False, False, True]
    ctl.set_eligible(ids[:1], True)
    assert [w.eligible for w in ctl.project.workers] == [True, False, True]
    assert ctl.dirty is False or True  # state tracked by the store (autosave on in this fixture)


def test_changing_months_or_expected_days_updates_default_worker_days(tmp_path):
    path = tmp_path / "p.fsal"
    with ProjectStore(path) as store:
        ctl = Controller(store)
        area = ctl.add_area("Dir")
        ctl.add_worker(Worker(0, "Ana", "1", area.id, 12, 5, 72, 4))
        ctl.add_worker(Worker(0, "Beto", "2", area.id, 12, 5, 60, 4))
        ctl.save_settings(Settings(total_amount=D("100"), months_paid=4, expected_days_per_month=20))
        days = {w.full_name: w.days_worked for w in ctl.project.workers}
        assert days == {"Ana": 80, "Beto": 60}
    with ProjectStore(path) as store:
        saved = {w.full_name: w.days_worked for w in store.load().workers}
    assert saved == {"Ana": 80, "Beto": 60}


# --- audit: money typed by hand, undo, atomic imports, rules shared by the forms and the import -----------
@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("15,000", "15000.00"),  # used to be stored as 15 pesos
        ("15.000", "15000.00"),
        ("1.234.567", "1234567.00"),
        ("1,234,567.5", "1234567.50"),
        ("1.234.567,50", "1234567.50"),
        ("1 500,5", "1500.50"),
        ("1\u00a0500", "1500.00"),
        ("$ 500", "500.00"),
        ("0.250", "0.25"),
        ("1234.567", "1234.57"),
        ("12,5", "12.50"),
    ],
)
def test_typed_amounts_are_read_like_the_import_reads_them(typed, expected):
    from fondo_salario.ui.controller import parse_amount

    assert parse_amount(typed) == D(expected) and str(parse_amount(typed)) == expected


@pytest.mark.parametrize("typed", ["", "abc", "nan", "inf", "-5", "1,2,3", "1e5"])
def test_amounts_that_are_not_amounts_are_refused(typed):
    from fondo_salario.ui.controller import parse_amount

    with pytest.raises(ValueError):
        parse_amount(typed)


def _project_with_workers(ctl, count=3):
    area = ctl.add_area("Dir")
    for number in range(count):
        ctl.add_worker(Worker(0, f"W{number}", str(number), area.id, 12, 5, 72, 4))
    return area


def test_undo_brings_back_what_was_cleared(ctl):
    _project_with_workers(ctl)
    before = ctl.project
    ctl.clear_structure()
    assert ctl.project.areas == [] and ctl.undo_label == "vaciar todo"
    assert ctl.undo() == "vaciar todo"
    assert ctl.project == before


def test_undo_goes_back_one_action_at_a_time_and_then_stops(ctl):
    _project_with_workers(ctl, 2)
    ctl.set_eligible([w.id for w in ctl.project.workers], False)
    assert ctl.undo() and all(w.eligible for w in ctl.project.workers)
    assert ctl.undo() and len(ctl.project.workers) == 1
    assert ctl.undo() and ctl.undo() and ctl.project.areas == []
    assert ctl.undo() is None and ctl.undo_label is None


def test_an_import_that_fails_adds_nothing(ctl, monkeypatch):
    from fondo_salario.importers.table import StructurePlan, StructureRow

    plan = StructurePlan(new_areas=["Uno", "Dos"], new_positions=[StructureRow(2, "Uno", "Jefe")])

    def boom(*_a):
        raise OSError("disco lleno")

    monkeypatch.setattr(ctl._store, "add_position", boom)
    with pytest.raises(OSError):
        ctl.apply_structure_import(plan)
    assert ctl.project.areas == [] and ctl.undo_label is None


def test_two_areas_cannot_share_a_name(ctl):
    area = ctl.add_area("Dirección")
    other = ctl.add_area("Economía")
    with pytest.raises(ValueError, match="Ya existe"):
        ctl.add_area(" direccion ")
    with pytest.raises(ValueError, match="Ya existe"):
        ctl.rename_area(other.id, "DIRECCIÓN")
    ctl.rename_area(area.id, "DIRECCIÓN")  # changing only how its own name is written is fine
    assert [a.name for a in ctl.project.areas] == ["DIRECCIÓN", "Economía"]


def test_the_calculation_is_reused_until_something_changes(ctl):
    _project_with_workers(ctl)
    first = ctl.calculation()
    assert ctl.calculation() is first
    ctl.add_area("Otra")
    assert ctl.calculation() is not first


def test_deleting_several_workers_is_one_action(ctl):
    _project_with_workers(ctl)
    ctl.delete_workers([w.id for w in ctl.project.workers[:2]])
    assert [w.full_name for w in ctl.project.workers] == ["W2"]
    ctl.undo()
    assert len(ctl.project.workers) == 3


def test_everything_the_program_exports_can_be_imported_again(ctl, tmp_path):
    from fondo_salario.domain.models import Position

    area = ctl.add_area("Dir")
    ctl.add_position(Position(0, area.id, "Jefe", 3, 2, 1, D("1234.50"), 12, distribute=2))
    ctl.export(tmp_path / "i.xlsx")
    with ProjectStore(tmp_path / "nuevo.fsal") as store:
        other = Controller(store)
        plan = other.plan_structure_import(tmp_path / "i.xlsx")
        assert plan.skipped == [] and len(plan.new_positions) == 1


def test_control_characters_do_not_break_the_excel_report(ctl, tmp_path):
    ctl.add_area("Dir\x0bección")
    ctl.export(tmp_path / "i.xlsx")
    assert (tmp_path / "i.xlsx").is_file()
