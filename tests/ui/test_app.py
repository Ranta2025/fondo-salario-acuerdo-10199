"""Window-level tests. They need a display (Xvfb on Linux); they are skipped when tkinter cannot start."""

import tkinter as tk
from decimal import Decimal as D

import pytest

from fondo_salario.domain.models import Position, Settings, Worker
from fondo_salario.persistence.sqlite_repo import ProjectStore
from fondo_salario.ui import app as app_module
from fondo_salario.ui.theme import PALETTE
from fondo_salario.ui.widgets import money_text


@pytest.fixture(autouse=True)
def _own_data_folder(tmp_path, monkeypatch):
    """Never touch the project, the preferences or the copies of whoever runs the tests."""
    monkeypatch.setenv("FONDO_SALARIO_DATA_DIR", str(tmp_path / "datos"))


@pytest.fixture
def window(tmp_path, monkeypatch):
    try:
        probe = tk.Tk()
        probe.destroy()
    except tk.TclError:
        pytest.skip("no display available")
    path = tmp_path / "p.fsal"
    with ProjectStore(path) as store:
        store.add_area("Dir")
    win = app_module.App(path)
    win.withdraw()
    win.update()
    yield win
    try:
        win.destroy()
    except tk.TclError:
        pass


def reopen(path):
    with ProjectStore(path) as store:
        return store.load()


def test_opens_with_four_steps_and_visible_file_controls(window):
    assert list(window.tabs) == ["1. Parámetros", "2. Áreas y cargos", "3. Trabajadores", "4. Resultados"]
    assert window.status.cget("text").endswith("Todo guardado")


def test_changes_are_persisted_automatically_without_asking(window, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("autosave must not ask to save")

    monkeypatch.setattr(app_module.messagebox, "askyesnocancel", boom)
    window.ctl.add_area("Nueva")
    window.update_status()
    assert "sin guardar" not in window.status.cget("text")
    assert window.status.cget("text").endswith("Todo guardado")
    path = window.project_path
    window.on_close()
    assert [a.name for a in reopen(path).areas] == ["Dir", "Nueva"]


def test_closing_with_nothing_pending_does_not_ask(window, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("should not ask")

    monkeypatch.setattr(app_module.messagebox, "askyesnocancel", boom)
    window.on_close()


def test_edited_parameters_are_applied_on_save(window):
    params = window.tabs["1. Parámetros"]
    params.vars["total"].set("500.25")
    assert params.edited and "sin guardar" in window.status.cget("text")
    assert window.save() is True
    assert window.ctl.project.settings.total_amount == D("500.25") and not params.edited
    assert reopen(window.project_path).settings.total_amount == D("500.25")


def test_invalid_parameters_block_saving(window, monkeypatch):
    errors = []
    monkeypatch.setattr(app_module.messagebox, "showerror", lambda *a, **k: errors.append(a))
    window.tabs["1. Parámetros"].vars["months"].set("abc")
    assert window.save() is False and errors


def test_results_tab_balances_with_vacancies_to_distribute(window):
    window.ctl.save_settings(Settings(total_amount=D("1000.00")))
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 2, 3, 1, D("100"), 3, distribute=2))
    window.ctl.add_worker(Worker(0, "Ana Prueba", "1", area.id, 12, 5, 72, 4))
    window.changed()
    results = window.tabs["4. Resultados"]
    assert "Cuadra" in results.summary.cget("text") and "No cuadra" not in results.summary.cget("text")
    assert (
        window.tabs["2. Áreas y cargos"].tree.item(f"p{window.ctl.project.positions[0].id}", "values")[3]
        == "2"
    )


def test_selftest_opens_and_closes_the_window(tmp_path):
    try:
        probe = tk.Tk()
        probe.destroy()
    except tk.TclError:
        pytest.skip("no display available")
    assert app_module.selftest() == 0
    assert app_module.main(["--selftest"]) == 0


def test_results_do_not_claim_balance_when_the_total_is_missing(window):
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("100"), 3))
    window.ctl.add_worker(Worker(0, "Ana Prueba", "1", area.id, 12, 5, 72, 4))
    window.changed()
    text = window.tabs["4. Resultados"].summary.cget("text")
    assert "Falta" in text and "Cuadra" not in text


def test_reset_button_restores_the_regulation_values(window):
    params = window.tabs["1. Parámetros"]
    params.vars["w_time"].set("0.50")
    params.vars["b_sen"].set("0:1, 10:5")
    params.use_regulation_values()
    assert params.vars["w_time"].get() == "0.20" and params.vars["w_con"].get() == "0.40"
    assert params.vars["b_sen"].get() == "0:1, 6:2, 11:3, 16:4, 21:5"


def _add_workers(window, count=3):
    area = window.ctl.project.areas[0]
    for i in range(count):
        window.ctl.add_worker(Worker(0, f"Trabajador {i}", str(i), area.id, 12, 5, 72, 4))
    window.changed()
    return window.tabs["3. Trabajadores"]


def _worker_rows(tab):
    """Worker rows of the grouped list (the area rows are only headings with the sum of coefficients)."""
    return [iid for area in tab.tree.get_children() for iid in tab.tree.get_children(area)]


def test_bulk_toggle_of_the_right_to_collect(window):
    tab = _add_workers(window)
    ids = _worker_rows(tab)
    tab.tree.selection_set(ids[:2])
    tab.revoke_right()
    assert [w.eligible for w in window.ctl.project.workers] == [False, False, True]
    tab.tree.selection_set(ids[:1])
    tab.grant_right()
    assert [w.eligible for w in window.ctl.project.workers] == [True, False, True]


def test_filter_by_right_to_collect(window):
    tab = _add_workers(window)
    window.ctl.set_eligible([window.ctl.project.workers[0].id], False)
    window.changed()
    tab.right_filter.set("Con derecho")
    tab.refresh()
    assert len(_worker_rows(tab)) == 2
    tab.right_filter.set("Sin derecho")
    tab.refresh()
    assert len(_worker_rows(tab)) == 1


def test_contribution_labels_follow_the_regulation():
    from fondo_salario.ui import values

    assert values.CONTRIBUTION_CHOICES == [
        "5 - Excepcional",
        "4 - Bueno",
        "3 - Satisfactorio",
        "2 - Regular",
        "1 - Sin bonificación",
    ]
    assert values.contribution_from_text("4 - Bueno") == 4
    assert values.contribution_from_text("1 - Sin bonificación") == 1
    assert values.contribution_label(3) == "3 - Satisfactorio"


# --- import with the fixed structure -------------------------------------------------------
def _book(tmp_path, workers=(), structure=()):
    from openpyxl import Workbook

    from fondo_salario.importers.table import (
        STRUCTURE_COLUMNS,
        STRUCTURE_SHEET,
        WORKERS_COLUMNS,
        WORKERS_SHEET,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = WORKERS_SHEET
    ws.append(WORKERS_COLUMNS)
    for row in workers:
        ws.append(row)
    ws = wb.create_sheet(STRUCTURE_SHEET)
    ws.append(STRUCTURE_COLUMNS)
    for row in structure:
        ws.append(row)
    path = tmp_path / "datos.xlsx"
    wb.save(path)
    return path


def _patch_dialogs(monkeypatch, path, agree=True):
    monkeypatch.setattr(app_module.filedialog, "askopenfilename", lambda *a, **k: str(path))
    seen = {"info": [], "error": [], "question": []}
    monkeypatch.setattr(app_module.messagebox, "showinfo", lambda t, m, **k: seen["info"].append(m))
    monkeypatch.setattr(app_module.messagebox, "showerror", lambda t, m, **k: seen["error"].append(m))

    def ask_ok(title, message, **kwargs):
        seen["question"].append(message)
        return agree

    monkeypatch.setattr(app_module.messagebox, "askokcancel", ask_ok)
    return seen


WORKER_ROW = ["Ana Uno", "00112233445", "Dir", "Técnico", "XII", 5, 72, 3, "Sí"]


def test_workers_import_adds_new_ones_after_confirming(window, monkeypatch, tmp_path):
    path = _book(tmp_path, workers=[WORKER_ROW, ["Beto Dos", "", "Dir", "", "III", 1, 72, 4, "No"]])
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["3. Trabajadores"].import_file()
    by_name = {w.full_name: w for w in window.ctl.project.workers}
    assert set(by_name) == {"Ana Uno", "Beto Dos"}
    assert (by_name["Ana Uno"].eligible, by_name["Beto Dos"].eligible) == (True, False)
    assert by_name["Ana Uno"].salary_group == 12 and "Trabajadores nuevos: 2" in seen["question"][0]
    assert "Trabajadores agregados: 2" in seen["info"][-1]


def test_import_never_changes_a_worker_that_already_exists(window, monkeypatch, tmp_path):
    area = window.ctl.project.areas[0]
    window.ctl.add_worker(Worker(0, "Ana Uno", "", area.id, 20, 9, 10, 5))
    path = _book(tmp_path, workers=[WORKER_ROW])
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["3. Trabajadores"].import_file()
    (ana,) = window.ctl.project.workers
    assert (ana.salary_group, ana.seniority_years, ana.national_id) == (20, 9, "")
    assert seen["question"] == [] and "No hay registros nuevos" in seen["info"][-1]


def test_declining_the_confirmation_adds_nothing(window, monkeypatch, tmp_path):
    path = _book(tmp_path, workers=[WORKER_ROW])
    _patch_dialogs(monkeypatch, path, agree=False)
    window.tabs["3. Trabajadores"].import_file()
    assert window.ctl.project.workers == []


def test_a_file_that_breaks_the_structure_is_refused_with_the_missing_columns(window, monkeypatch, tmp_path):
    path = tmp_path / "otro.csv"
    path.write_text("nombre;area;edad\nAna;Dir;3\n", encoding="utf-8")
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["3. Trabajadores"].import_file()
    assert window.ctl.project.workers == []
    assert "Faltan estas columnas" in seen["error"][0] and "Carné de identidad" in seen["error"][0]


def test_rows_with_problems_are_listed_and_the_rest_is_imported(window, monkeypatch, tmp_path):
    bad_area = ["Carla Tres", "", "No existe", "", "III", 1, 72, 4, "No"]
    bad_group = ["Dani Cuatro", "", "Dir", "", "ZZZ", 1, 72, 4, "No"]
    path = _book(tmp_path, workers=[WORKER_ROW, bad_area, bad_group])
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["3. Trabajadores"].import_file()
    assert [w.full_name for w in window.ctl.project.workers] == ["Ana Uno"]
    assert "el área «No existe» no existe" in seen["question"][0] and "grupo" in seen["question"][0]


def test_structure_import_adds_areas_and_positions(window, monkeypatch, tmp_path):
    structure = [
        ["Dir", "Jefe", 2, 1, 0, None, 6060, 3],
        ["Economía", "Contador", 1, 1, 0, 1, 4000, 3],
        ["Archivo"],
    ]
    path = _book(tmp_path, structure=structure)
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["2. Áreas y cargos"].import_excel()
    project = window.ctl.project
    assert [a.name for a in project.areas] == ["Dir", "Economía", "Archivo"]
    assert {(p.name, p.vacant, p.salary) for p in project.positions} == {
        ("Jefe", 1, D("6060")),
        ("Contador", 1, D("4000")),
    }
    assert "Áreas nuevas: 2" in seen["question"][0] and "Cargos nuevos: 2" in seen["question"][0]
    assert window.ctl.project.positions[0].distribute is None


def test_template_has_the_structure_and_can_be_saved(window, monkeypatch, tmp_path):
    from openpyxl import load_workbook

    out = tmp_path / "plantilla.xlsx"
    monkeypatch.setattr(app_module.filedialog, "asksaveasfilename", lambda *a, **k: str(out))
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda *a, **k: False)
    window.save_template()
    wb = load_workbook(out)
    assert wb.sheetnames == ["Trabajadores", "Áreas y cargos", "Instrucciones"]
    assert [c.value for c in wb["Trabajadores"][1]][:3] == [
        "Nombre y apellidos",
        "Carné de identidad",
        "Área",
    ]


def test_clear_workers_asks_first_and_keeps_areas(window, monkeypatch):
    area = window.ctl.project.areas[0]
    window.ctl.add_worker(Worker(0, "Ana Uno", "", area.id, 12, 5, 72, 3))
    tab = window.tabs["3. Trabajadores"]
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda *a, **k: False)
    tab.clear_all()
    assert len(window.ctl.project.workers) == 1  # declined
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda *a, **k: True)
    tab.clear_all()
    assert window.ctl.project.workers == [] and len(window.ctl.project.areas) == 1


def test_clear_everything_removes_areas_positions_and_workers(window, monkeypatch):
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("100"), 1))
    window.ctl.add_worker(Worker(0, "Ana Uno", "", area.id, 12, 5, 72, 3))
    asked = []
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda t, m, **k: asked.append(m) or True)
    window.tabs["2. Áreas y cargos"].clear_all()
    project = window.ctl.project
    assert project.areas == [] and project.positions == [] and project.workers == []
    assert "TODAS las áreas" in asked[0] and "trabajadores (1)" in asked[0]
    monkeypatch.setattr(app_module.messagebox, "showinfo", lambda *a, **k: asked.append("info"))
    window.tabs["2. Áreas y cargos"].clear_all()  # nothing left: says so instead of asking
    assert asked[-1] == "info"


def test_structure_file_without_the_titles_is_refused(window, monkeypatch, tmp_path):
    path = tmp_path / "areas.csv"
    path.write_text("area;puesto\nDir;Jefe\n", encoding="utf-8")
    seen = _patch_dialogs(monkeypatch, path)
    window.tabs["2. Áreas y cargos"].import_excel()
    assert "Faltan estas columnas" in seen["error"][0] and "Vacantes a distribuir" in seen["error"][0]
    assert window.ctl.project.positions == []


def test_a_failing_write_is_reported_and_the_screen_refreshes(window, monkeypatch, tmp_path):
    path = _book(tmp_path, workers=[WORKER_ROW])
    seen = _patch_dialogs(monkeypatch, path)

    def boom(plan):
        raise RuntimeError("disco lleno")

    monkeypatch.setattr(window.ctl, "apply_workers_import", boom)
    window.tabs["3. Trabajadores"].import_file()
    assert "interrumpió" in seen["error"][0] and "disco lleno" in seen["error"][0]


def test_workers_are_grouped_by_area_with_the_sum_of_their_coefficients(window):
    from fondo_salario.ui.controller import coefficient_sums

    window.ctl.save_settings(Settings(total_amount=D("1000.00"), months_paid=3))
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 2, 2, 0, D("1000"), 3))
    window.ctl.add_worker(Worker(0, "Ana", "1", area.id, 12, 5, 72, 4))
    window.ctl.add_worker(Worker(0, "Beto", "2", area.id, 3, 1, 72, 3))
    window.changed()
    tab = window.tabs["3. Trabajadores"]
    (area_row,) = tab.tree.get_children()
    result = window.ctl.calculation()
    expected = sum(r.coefficient for r in result.workers)
    assert tab.tree.item(area_row, "values")[-2] == f"{expected:.2f}" and "(2)" in tab.tree.item(
        area_row, "text"
    )
    assert coefficient_sums(result) == {area.id: expected}
    child_values = [tab.tree.item(i, "values")[-2] for i in tab.tree.get_children(area_row)]
    assert sorted(child_values) == sorted(f"{r.coefficient:.2f}" for r in result.workers)


def test_selecting_only_an_area_row_does_not_touch_workers(window, monkeypatch):
    tab = _add_workers(window)
    monkeypatch.setattr(app_module.messagebox, "showinfo", lambda *a, **k: None)
    tab.tree.selection_set(tab.tree.get_children()[:1])
    tab.revoke_right()
    assert all(w.eligible for w in window.ctl.project.workers)


def test_structure_table_shows_area_subtotals_and_a_total_row_without_adding_months(window):
    area = window.ctl.project.areas[0]
    other = window.ctl.add_area("Eco")
    window.ctl.add_position(Position(0, area.id, "Jefe", 2, 1, 1, D("1000"), 3, None))
    window.ctl.add_position(Position(0, area.id, "Chofer", 1, 1, 0, D("500"), 3, None))
    window.ctl.add_position(Position(0, other.id, "Contador", 3, 2, 0, D("200"), 3, 1))
    window.changed()
    tab = window.tabs["2. Áreas y cargos"]
    (total_row,) = tab.totals.get_children()
    total = tab.totals.item(total_row, "values")
    # approved, vacant, temp, to distribute, salary, months (blank), unexecuted, % of total, amount to pay
    assert tuple(total) == ("6", "4", "1", "4", "1,700.00", "", "8,100.00", "100.00", "0.00")
    assert tuple(tab.tree.item(f"a{area.id}", "values"))[:4] == ("3", "2", "1", "3")
    assert tab.totals.item(total_row, "text") == "TOTAL"


def test_diagnostic_button_refuses_when_there_is_nobody_to_pay(window, monkeypatch):
    shown = []
    monkeypatch.setattr(app_module.messagebox, "showinfo", lambda t, m, **k: shown.append(m))
    window.export_diagnostic()
    assert shown and "monto real" in shown[0]


def test_diagnostic_is_saved_as_a_word_file(window, monkeypatch, tmp_path):
    window.ctl.save_settings(Settings(total_amount=D("1000.00"), months_paid=3))
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("1000"), 3))
    window.ctl.add_worker(Worker(0, "Ana Uno", "", area.id, 12, 5, 72, 4))
    window.changed()
    out = tmp_path / "diagnostico.docx"
    monkeypatch.setattr(app_module.filedialog, "asksaveasfilename", lambda *a, **k: str(out))
    shown = []
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda t, m, **k: shown.append(m))
    window.export_diagnostic()
    import zipfile

    with zipfile.ZipFile(out) as package:
        assert b"Ana Uno" in package.read("word/document.xml")
    assert "Diagnóstico guardado" in shown[-1]


def test_diagnostic_save_errors_are_reported_and_cancelling_does_nothing(window, monkeypatch, tmp_path):
    window.ctl.save_settings(Settings(total_amount=D("1000.00"), months_paid=3))
    area = window.ctl.project.areas[0]
    window.ctl.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("1000"), 3))
    window.ctl.add_worker(Worker(0, "Ana Uno", "", area.id, 12, 5, 72, 4))
    window.changed()
    shown, errors = [], []
    monkeypatch.setattr(app_module.messagebox, "showinfo", lambda t, m, **k: shown.append(m))
    monkeypatch.setattr(app_module.messagebox, "showerror", lambda t, m, **k: errors.append(m))
    monkeypatch.setattr(app_module.filedialog, "asksaveasfilename", lambda *a, **k: "")
    window.export_diagnostic()
    assert shown == [] and errors == []  # cancelled
    monkeypatch.setattr(
        app_module.filedialog, "asksaveasfilename", lambda *a, **k: str(tmp_path / "no" / "d.docx")
    )
    window.export_diagnostic()
    assert errors and "No se pudo guardar" in errors[0] and shown == []


def _balanced_project(window):
    window.ctl.save_settings(Settings(total_amount=D("1000.00"), months_paid=3))
    area = window.ctl.project.areas[0]
    other = window.ctl.add_area("Eco")
    window.ctl.add_position(Position(0, area.id, "Jefe", 2, 2, 0, D("1000"), 3))
    window.ctl.add_position(Position(0, other.id, "Contador", 1, 1, 0, D("1000"), 3))
    window.ctl.add_worker(Worker(0, "Ana", "1", area.id, 12, 5, 72, 4, eligible=True))
    window.ctl.add_worker(Worker(0, "Beto", "2", other.id, 3, 1, 72, 3, eligible=True))
    window.ctl.add_worker(Worker(0, "Caro", "3", other.id, 3, 1, 72, 3, eligible=False))
    window.changed()
    return window.ctl.calculation(), area, other


def test_structure_table_shows_the_share_and_amount_of_each_area(window):
    result, area, other = _balanced_project(window)
    tab = window.tabs["2. Áreas y cargos"]
    by_area = {a.area.id: a for a in result.areas}
    for a in (area, other):
        values = tab.tree.item(f"a{a.id}", "values")
        assert tuple(values[-2:]) == (f"{by_area[a.id].pct:.2f}", money_text(by_area[a.id].amount))
        (child,) = tab.tree.get_children(f"a{a.id}")
        assert tuple(tab.tree.item(child, "values")[-2:]) == ("", "")  # positions carry no amount
    (total_row,) = tab.totals.get_children()
    assert tuple(tab.totals.item(total_row, "values")[-2:]) == ("100.00", "1,000.00")


def test_workers_table_shows_the_amount_of_each_worker_and_the_total_of_each_area(window):
    result, area, other = _balanced_project(window)
    tab = window.tabs["3. Trabajadores"]
    by_worker = {r.worker.id: r for r in result.workers}
    for area_id in (area.id, other.id):
        expected = sum(r.amount for r in result.workers if r.worker.area_id == area_id)
        assert tab.tree.item(f"a{area_id}", "values")[-1] == money_text(expected)
        for child in tab.tree.get_children(f"a{area_id}"):
            assert tab.tree.item(child, "values")[-1] == money_text(by_worker[int(child)].amount)


def test_results_tab_has_only_two_small_total_tables(window):
    result, _area, _other = _balanced_project(window)
    tab = window.tabs["4. Resultados"]
    assert not hasattr(tab, "workers") and not hasattr(tab, "areas")
    (area_row,) = tab.area_totals.get_children()
    # approved, vacant, temp, to distribute, unexecuted, % of total, amount to pay
    assert tuple(tab.area_totals.item(area_row, "values")) == (
        "3", "3", "0", "3", "9,000.00", "100.00", "1,000.00",
    )  # fmt: skip
    (worker_row,) = tab.worker_totals.get_children()
    coefficients = sum(r.coefficient for r in result.workers)
    # workers, with the right to collect, collecting, sum of coefficients, amount to collect
    assert tuple(tab.worker_totals.item(worker_row, "values")) == (
        "3", "2", "2", f"{coefficients:.2f}", "1,000.00",
    )  # fmt: skip


def test_results_summary_line_keeps_its_text_and_colour(window):
    _balanced_project(window)
    summary = window.tabs["4. Resultados"].summary
    assert (
        summary.cget("text")
        == "A distribuir: 1,000.00     Repartido: 1,000.00     Cobran: 2 de 3     ✓ Cuadra"
    )
    assert str(summary.cget("foreground")) == app_module.COLOR_OK


def test_parameters_include_months_and_expected_days_and_save_them(window):
    params = window.tabs["1. Parámetros"]
    assert (params.vars["months"].get(), params.vars["days"].get()) == ("3", "24")
    area = window.ctl.project.areas[0]
    worker = window.ctl.add_worker(Worker(0, "Ana Prueba", "1", area.id, 12, 5, 72, 4))
    window.changed()
    params.vars["months"].set("5")
    params.vars["days"].set("20")
    assert window.save() is True
    saved = reopen(window.project_path).settings
    assert (saved.months_paid, saved.expected_days_per_month) == (5, 20)
    assert window.ctl.worker(worker.id).days_worked == 100
    assert window.tabs["3. Trabajadores"].tree.item(str(worker.id), "values")[4] == "100"


def _fail_asking(*_a, **_k):
    raise AssertionError("must not ask to create or open a project")


@pytest.fixture
def default_app(tmp_path, monkeypatch):
    try:
        probe = tk.Tk()
        probe.destroy()
    except tk.TclError:
        pytest.skip("no display available")
    data = tmp_path / "datos"
    monkeypatch.setenv("FONDO_SALARIO_DATA_DIR", str(data))
    opened = []

    def start():
        win = app_module.App()
        win.withdraw()
        win.update()
        opened.append(win)
        return win

    yield start, data
    for win in opened:
        try:
            win.destroy()
        except tk.TclError:
            pass


def test_startup_opens_one_persistent_project_created_by_itself(default_app, monkeypatch):
    start, data = default_app
    monkeypatch.setattr(app_module.messagebox, "askyesnocancel", _fail_asking)
    window = start()
    assert window.ctl is not None
    assert window.project_path == data / "fondo-de-salario.fsal"
    assert window.project_path.is_file()
    assert window.status.cget("text").endswith("Todo guardado")


def test_the_same_project_keeps_what_was_done_after_closing_and_starting_again(default_app):
    start, data = default_app
    first = start()
    first.ctl.add_area("Guardada")
    first.update_status()
    assert "sin guardar" not in first.status.cget("text")
    first.on_close()
    second = start()
    assert second.project_path == data / "fondo-de-salario.fsal"
    assert [a.name for a in second.ctl.project.areas] == ["Guardada"]


def test_loading_a_project_makes_it_the_one_used_from_then_on(default_app, tmp_path, monkeypatch):
    start, _data = default_app
    current = tmp_path / "la-de-abuela.fsal"
    with ProjectStore(current) as store:
        store.add_area("Abuela")
    window = start()
    monkeypatch.setattr(app_module.filedialog, "askopenfilename", lambda *a, **k: str(current))
    window.ask_open_project()
    assert window.project_path == current
    assert [a.name for a in window.ctl.project.areas] == ["Abuela"]
    window.on_close()
    again = start()
    assert again.project_path == current
    assert [a.name for a in again.ctl.project.areas] == ["Abuela"]


def test_an_unreadable_pointer_falls_back_to_the_apps_own_project(default_app):
    start, data = default_app
    data.mkdir(parents=True, exist_ok=True)
    (data / "proyecto.txt").write_bytes(b"\xff\xfe\x00corrupt")
    window = start()
    assert window.ctl is not None
    assert window.project_path == data / "fondo-de-salario.fsal"


def test_a_project_still_loads_when_the_pointer_cannot_be_written(default_app, tmp_path, monkeypatch):
    import shutil

    start, data = default_app
    current = tmp_path / "la-de-abuela.fsal"
    with ProjectStore(current) as store:
        store.add_area("Abuela")
    window = start()
    shutil.rmtree(data)
    data.write_text("no es una carpeta", encoding="utf-8")  # writing the pointer now fails
    monkeypatch.setattr(app_module.filedialog, "askopenfilename", lambda *a, **k: str(current))
    window.ask_open_project()
    assert window.project_path == current
    assert [a.name for a in window.ctl.project.areas] == ["Abuela"]
    assert window.status.cget("text").startswith(f"Proyecto: {current.name}")


def test_new_worker_days_default_to_months_times_expected_days_and_stay_editable(window, monkeypatch):
    seen = []

    def fake_form(_parent, _title, _fields, initial, _build):
        seen.append(dict(initial))
        return None

    monkeypatch.setattr("fondo_salario.ui.forms.ask_form", fake_form)
    window.ctl.save_settings(Settings(total_amount=D("0"), months_paid=4, expected_days_per_month=20))
    tab = window.tabs["3. Trabajadores"]
    tab.add()
    assert seen[-1]["days"] == 80  # Meses a pagar (4) × Días esperados por mes (20)
    window.ctl.add_worker(Worker(0, "Ana Prueba", "1", window.ctl.project.areas[0].id, 12, 5, 55, 4))
    tab.refresh()
    tab.tree.selection_set(str(window.ctl.project.workers[0].id))
    tab.edit()
    assert seen[-1]["days"] == 55  # the stored value: the default can be changed


def test_icon_assets_exist_and_the_bundled_path_is_preferred(tmp_path, monkeypatch):
    assert app_module.asset_path("icon.png").is_file()
    assert app_module.asset_path("icon.ico").is_file()
    bundled = tmp_path / "meipass"
    folder = bundled / "fondo_salario" / "assets"
    folder.mkdir(parents=True)
    icon = folder / "icon.png"
    icon.write_bytes(b"png")
    monkeypatch.setattr(app_module.sys, "_MEIPASS", str(bundled), raising=False)
    assert app_module.asset_path("icon.png") == icon


def test_window_loads_the_icon_and_uses_the_palette(window):
    assert window._icon_image.width() > 0 and window._icon_image.height() > 0
    assert str(window.cget("background")) == PALETTE["bg"]
    issues = window.tabs["4. Resultados"].issues
    assert str(issues.cget("background")) == PALETTE["issues_bg"]
    odd = window.tabs["3. Trabajadores"].tree.tag_configure("odd", "background")
    assert str(odd) == PALETTE["stripe"]
