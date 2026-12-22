"""What makes the program comfortable and forgiving: undo, text size, safety copies, clear failures."""

import sqlite3
import tkinter as tk
from datetime import date
from decimal import Decimal as D

import pytest

from fondo_salario import __version__, paths
from fondo_salario.domain.models import Position, Settings, Worker
from fondo_salario.persistence.safety import COPIES_KEPT, copies_folder, daily_copy, existing_copies
from fondo_salario.persistence.sqlite_repo import ProjectStore
from fondo_salario.ui import app as app_module
from fondo_salario.ui.preferences import DEFAULT_FONT_SIZE, Preferences, load_preferences, save_preferences
from fondo_salario.ui.system import SingleInstance
from fondo_salario.ui.widgets import FlowBar

STRUCTURE, WORKERS = "2. Áreas y cargos", "3. Trabajadores"


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    folder = tmp_path / "datos"
    monkeypatch.setenv("FONDO_SALARIO_DATA_DIR", str(folder))
    return folder


@pytest.fixture
def start(data):
    try:
        tk.Tk().destroy()
    except tk.TclError:
        pytest.skip("no display available")
    opened = []

    def run(path=None):
        window = app_module.App(path)
        window.update()
        opened.append(window)
        return window

    yield run
    for window in opened:
        try:
            window.destroy()
        except tk.TclError:
            pass


@pytest.fixture
def window(start):
    win = start()
    area = win.ctl.add_area("Dirección")
    other = win.ctl.add_area("Economía")
    win.ctl.add_position(Position(0, area.id, "Jefe", 2, 1, 0, D("1000"), 3))
    for name, where in (("José Pérez", area), ("Ana Ruiz", other), ("Beto Díaz", other)):
        win.ctl.add_worker(Worker(0, name, "", where.id, 12, 5, 72, 4, eligible=False))
    win.changed()
    return win


@pytest.fixture
def dialogs(monkeypatch):
    seen = []
    for name, answer in (
        ("showinfo", "ok"),
        ("showwarning", "ok"),
        ("showerror", "ok"),
        ("askyesno", True),
        ("askokcancel", True),
    ):

        def fake(title, message, *_a, answer=answer, name=name, **_k):
            seen.append((name, message))
            return answer

        monkeypatch.setattr(app_module.messagebox, name, fake)
    return seen


# -- undo -----------------------------------------------------------------------------------
def test_what_was_emptied_by_mistake_comes_back_with_the_undo_button(window, dialogs):
    before = window.ctl.project
    window.tabs[STRUCTURE].clear_all()
    assert "Deshacer" in dialogs[0][1] and "cierre sin guardar" not in dialogs[0][1]
    assert window.ctl.project.workers == [] and "Deshacer" in window.status.cget("text")
    window.undo_button.invoke()
    assert window.ctl.project == before
    assert len(window.tabs[WORKERS].tree.get_children()) == 2


def test_the_undo_button_is_off_when_there_is_nothing_to_undo(start):
    win = start()
    assert str(win.undo_button.cget("state")) == "disabled"
    win.ctl.add_area("Una")
    win.changed()
    assert str(win.undo_button.cget("state")) == "normal"


def test_several_marked_workers_are_deleted_together(window, dialogs):
    tab = window.tabs[WORKERS]
    tab.tree.selection_set([str(w.id) for w in window.ctl.project.workers[:2]])
    tab.delete()
    assert "2 trabajadores" in dialogs[0][1]
    assert [w.full_name for w in window.ctl.project.workers] == ["Beto Díaz"]


# -- lists that keep their place --------------------------------------------------------------
def test_the_list_keeps_what_was_selected_and_closed_after_a_change(window):
    tab = window.tabs[WORKERS]
    first, second = tab.tree.get_children()
    tab.tree.item(first, open=False)
    chosen = tab.tree.get_children(second)[1]
    tab.tree.selection_set(chosen)
    tab.grant_right()
    assert tab.tree.selection() == (chosen,)
    assert not tab.tree.item(first, "open") and tab.tree.item(second, "open")


def test_searching_ignores_accents_and_waits_for_the_typing(window):
    tab = window.tabs[WORKERS]
    tab.search.set("jose pe")
    assert tab._search_timer is not None  # nothing is filtered while the user is still typing
    tab._search_now()
    (area,) = tab.tree.get_children()
    assert [tab.tree.item(i, "text") for i in tab.tree.get_children(area)] == ["José Pérez"]
    tab.clear_filters()
    assert len(tab.tree.get_children()) == 2


def test_a_new_position_is_selected_in_its_open_area(window, monkeypatch):
    tab = window.tabs[STRUCTURE]
    area = window.ctl.project.areas[1]
    tab.tree.item(f"a{area.id}", open=False)
    tab.tree.selection_set(f"a{area.id}")
    new = Position(0, area.id, "Contador", 1, 1, 0, D("500"), 3)
    monkeypatch.setattr("fondo_salario.ui.forms.ask_form", lambda *a, **k: new)
    tab.add_position()
    (row,) = tab.tree.get_children(f"a{area.id}")
    assert tab.tree.selection() == (row,) and tab.tree.item(f"a{area.id}", "open")


def _position_builder(window, monkeypatch):
    """The function that checks the form of a position."""
    found = {}

    def fake(_parent, _title, _fields, initial, build, **_k):
        found.update(initial=initial, build=build)

    monkeypatch.setattr("fondo_salario.ui.forms.ask_form", fake)
    tab = window.tabs[STRUCTURE]
    tab.tree.selection_set(f"p{window.ctl.project.positions[0].id}")
    tab.edit()
    return found["initial"], found["build"]


def test_the_form_follows_the_same_rules_as_the_import(window, monkeypatch):
    initial, build = _position_builder(window, monkeypatch)
    typed = {**{k: str(v) for k, v in initial.items()}}
    with pytest.raises(ValueError, match="superan las plazas aprobadas"):
        build({**typed, "vacant": "5"})
    assert build({**typed, "months": "18"}).months_unexecuted == 18
    assert build({**typed, "salary": "15,000"}).salary == D("15000")


def test_a_salary_that_is_not_touched_keeps_its_exact_value(window, monkeypatch):
    from dataclasses import replace

    position = window.ctl.project.positions[0]
    window.ctl.update_position(replace(position, salary=D("606.125")))
    window.changed()
    initial, build = _position_builder(window, monkeypatch)
    assert build({k: str(v) for k, v in initial.items()}).salary == D("606.125")


# -- parameters -------------------------------------------------------------------------------
def test_an_amount_with_thousands_separator_is_not_taken_as_pesos(window):
    params = window.tabs["1. Parámetros"]
    params.vars["total"].set("15,000")
    assert window.save() and window.ctl.project.settings.total_amount == D("15000")
    assert params.vars["total"].get() == "15,000.00"


def test_closing_saves_what_was_typed_without_asking(window, dialogs):
    path = window.project_path
    window.tabs["1. Parámetros"].vars["total"].set("2500")
    window.on_close()
    assert dialogs == []
    with ProjectStore(path) as store:
        assert store.load().settings.total_amount == D("2500")


def test_closing_with_an_impossible_value_explains_it_and_can_stay(window, dialogs, monkeypatch):
    window.tabs["1. Parámetros"].vars["months"].set("99")
    monkeypatch.setattr(app_module.messagebox, "askyesno", lambda t, m, **k: dialogs.append(m) and False)
    window.on_close()
    assert "Meses a pagar" in dialogs[0] and window.winfo_exists()


@pytest.mark.parametrize("weight", ["nan", "inf", "2", "-0.1", "x"])
def test_impossible_weights_are_refused(window, dialogs, weight):
    window.tabs["1. Parámetros"].vars["w_time"].set(weight)
    assert window.save() is False and "Peso: tiempo trabajado" in dialogs[0][1]


def test_the_steps_say_what_is_missing_and_what_is_ready(window):
    texts = [text.cget("text") for _mark, text in window.tabs["1. Parámetros"].steps]
    assert "Falta escribir el monto" in texts[0] and "derecho a cobro" in texts[2]
    window.ctl.save_settings(Settings(total_amount=D("900")))
    window.ctl.set_eligible([w.id for w in window.ctl.project.workers], True)
    window.changed()
    assert [window.notebook.tab(i, "text")[-1] for i in range(4)] == ["✓"] * 4


# -- text size and bars -------------------------------------------------------------------------
def test_the_text_size_changes_at_once_and_is_remembered(start):
    win = start()
    win.preferences.font_size = 12
    font = tk.font.nametofont("TkDefaultFont", root=win)
    win.change_text_size(-1)
    assert font.actual("size") == 11
    win.change_text_size(-1)  # the smallest one: it stays and says so
    assert font.actual("size") == 11 and "más pequeña" in win.status.cget("text")
    win.on_close()
    assert start().preferences.font_size == 11


def test_a_text_size_too_big_for_the_screen_is_reduced(start, data, monkeypatch):
    save_preferences(data / "preferencias.json", Preferences(font_size=18))
    monkeypatch.setattr(app_module, "text_sizes_that_fit", lambda _root: [11, 12, 13])
    assert start().preferences.font_size == 13


@pytest.mark.parametrize("text", ["", "[]", "{", '{"font_size": 900}', '{"font_size": "x"}', '{"otra": 1}'])
def test_damaged_preferences_are_ignored(tmp_path, text):
    (tmp_path / "p.json").write_text(text)
    assert load_preferences(tmp_path / "p.json").font_size == DEFAULT_FONT_SIZE


def test_buttons_that_do_not_fit_go_to_the_next_line(start):
    win = start()
    top = tk.Toplevel(win)
    bar = FlowBar(top)
    bar.pack(fill="x")
    buttons = [bar.button(f"Botón número {n}", None) for n in range(4)]
    top.geometry("2000x300")
    top.update()
    assert len({b.winfo_y() for b in buttons}) == 1
    top.geometry("300x300")
    top.update()
    assert len({b.winfo_y() for b in buttons}) == 4
    assert all(b.winfo_x() + b.winfo_width() <= 300 for b in buttons)
    assert bar.winfo_height() >= buttons[-1].winfo_y() + buttons[-1].winfo_height()


# -- safety copies and damaged files --------------------------------------------------------------
def test_a_copy_is_made_every_day_and_the_oldest_ones_are_deleted(tmp_path):
    with ProjectStore(tmp_path / "p.fsal") as store:
        assert daily_copy(store, tmp_path / "copias") is None  # nothing worth copying yet
        store.add_area("Dir")
        for day in range(1, COPIES_KEPT + 4):
            assert daily_copy(store, tmp_path / "copias", date(2026, 1, day))
        assert daily_copy(store, tmp_path / "copias", date(2026, 1, day)) is None  # once a day
    names = [p.stem for p in existing_copies(copies_folder(tmp_path / "copias", tmp_path / "p.fsal"))]
    assert len(names) == COPIES_KEPT and names[0] == "copia 2026-01-23" and names[-1] == "copia 2026-01-04"


def test_a_copy_can_be_recovered_and_that_can_be_undone(start, dialogs, monkeypatch):
    first = start()
    first.ctl.add_area("De ayer")
    first.on_close()
    win = start()  # opening makes today's copy
    win.ctl.clear_structure()
    win.ctl.add_area("De hoy")
    (copy,) = existing_copies(copies_folder(paths.copies_dir(), win.project_path))
    monkeypatch.setattr(app_module.filedialog, "askopenfilename", lambda **k: str(copy))
    win.recover_copy()
    assert [a.name for a in win.ctl.project.areas] == ["De ayer"]
    win.undo()
    assert [a.name for a in win.ctl.project.areas] == ["De hoy"]


def test_a_damaged_project_is_kept_apart_and_the_last_copy_is_used(start, dialogs, data):
    first = start()
    first.ctl.add_area("Importante")
    first.on_close()
    start().on_close()  # makes the copy
    project = data / "fondo-de-salario.fsal"
    project.write_bytes(b"dato roto " * 100)
    win = start()
    assert [a.name for a in win.ctl.project.areas] == ["Importante"]
    assert "dañado" in dialogs[-1][1]
    (aside,) = data.glob("*dañado*")
    assert aside.read_bytes().startswith(b"dato roto")


def test_a_project_on_an_unplugged_memory_stick_is_explained(start, dialogs, data, tmp_path):
    data.mkdir()
    (data / "proyecto.txt").write_text(str(tmp_path / "usb" / "abuela.fsal"), encoding="utf-8")
    win = start()
    win.after(400, win.quit)
    win.mainloop()
    assert "abuela.fsal" in dialogs[-1][1] and "USB" in dialogs[-1][1]
    assert win.ctl is not None and (data / "proyecto.txt").read_text(encoding="utf-8").endswith("abuela.fsal")


def test_a_copy_that_cannot_be_written_is_explained(window, dialogs, monkeypatch, tmp_path):
    monkeypatch.setattr(
        app_module.filedialog, "asksaveasfilename", lambda **k: str(tmp_path / "no" / "c.fsal")
    )
    window.save_copy()
    assert dialogs[-1][0] == "showerror"


# -- failures ---------------------------------------------------------------------------------------
def test_an_unexpected_failure_is_explained_and_written_down(window, dialogs, data):
    def boom():
        raise sqlite3.OperationalError("disk I/O error")

    window.after(1, boom)
    window.after(50, window.quit)
    window.mainloop()
    assert dialogs[-1][0] == "showerror" and "memoria USB" in dialogs[-1][1]
    assert "disk I/O error" in (data / "errores.log").read_text(encoding="utf-8")


def test_only_one_window_can_be_open(tmp_path):
    first, second = SingleInstance(tmp_path), SingleInstance(tmp_path)
    assert first.acquire() and not second.acquire()
    first.release()
    assert second.acquire()
    second.release()


def test_a_second_start_does_not_open_another_window(data, dialogs, start, monkeypatch):
    monkeypatch.setattr(app_module, "App", lambda *_a: pytest.fail("a second window was opened"))
    first = SingleInstance(paths.app_data_dir())
    assert first.acquire()
    assert app_module.main([]) == 0
    first.release()
    assert "ya está abierto" in dialogs[-1][1]


def test_after_an_update_the_program_says_so_once(start, data):
    save_preferences(data / "preferencias.json", Preferences(last_version="0.0.1"))
    win = start()
    win.greet_new_version()
    assert __version__ in win.status.cget("text")
    win.on_close()
    again = start()
    again.greet_new_version()
    assert "actualizó" not in again.status.cget("text")


def test_old_downloads_are_deleted_but_a_cut_one_can_go_on(start):
    folder = paths.updates_dir()
    (folder / "version-0.1.0" / "x").mkdir(parents=True)
    for name in (
        "FondoSalario-0.1.0.zip",
        f"FondoSalario-{__version__}.zip.part",
        "FondoSalario-99.0.0.zip.part",
    ):
        (folder / name).write_bytes(b"x")
    start().clean_updates()
    assert [p.name for p in folder.iterdir()] == ["FondoSalario-99.0.0.zip.part"]


def test_closing_while_a_search_is_waiting_leaves_nothing_behind(window):
    window.tabs[WORKERS].search.set("a")
    window.on_close()  # Tk would complain about the timer of a window that no longer exists


def test_a_second_start_with_a_project_says_that_it_was_not_opened(
    data, dialogs, start, monkeypatch, tmp_path
):
    monkeypatch.setattr(app_module, "App", lambda *_a: pytest.fail("a second window was opened"))
    monkeypatch.setattr(SingleInstance, "show_the_open_one", lambda _self: True)
    first = SingleInstance(paths.app_data_dir())
    assert first.acquire()
    assert app_module.main([str(tmp_path / "otro.fsal")]) == 1
    first.release()
    assert (
        dialogs[-1][0] == "showwarning" and "otro.fsal" in dialogs[-1][1] and "no se abrió" in dialogs[-1][1]
    )


def test_a_damaged_copy_is_skipped_when_recovering(start, dialogs, data):
    first = start()
    first.ctl.add_area("Buena")
    first.on_close()
    start().on_close()  # makes today's copy
    project = data / "fondo-de-salario.fsal"
    copies = copies_folder(paths.copies_dir(), project)
    (copies / "copia 2999-01-01.fsal").write_bytes(b"rota " * 200)
    (copies / "copia 2999-01-02.fsal").touch()
    project.write_bytes(b"dato roto " * 100)
    assert [a.name for a in start().ctl.project.areas] == ["Buena"]


def test_the_program_can_be_closed_when_the_drive_is_gone(window, dialogs, monkeypatch):
    def gone():
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(window.ctl, "save", gone)
    window.on_close()
    assert "USB" in dialogs[0][1] and window.store is None


def test_undo_while_typing_only_takes_back_the_typing(window):
    areas = len(window.ctl.project.areas)
    window.tabs["1. Parámetros"].vars["total"].set("999")
    window.update()
    window.undo_button.invoke()
    assert window.tabs["1. Parámetros"].vars["total"].get() == "0.00"
    assert len(window.ctl.project.areas) == areas and len(window.ctl.project.workers) == 3


def test_a_folder_that_cannot_lock_files_does_not_block_the_program(tmp_path, monkeypatch):
    import errno

    from fondo_salario.ui import system

    if system.WINDOWS:
        pytest.skip("uses the Linux lock")
    import fcntl

    def unsupported(*_a):
        raise OSError(errno.ENOLCK, "no locks")

    monkeypatch.setattr(fcntl, "flock", unsupported)
    assert SingleInstance(tmp_path).acquire()


def test_a_new_worker_hidden_by_the_search_is_shown(window, monkeypatch):
    tab = window.tabs[WORKERS]
    tab.search.set("beto")
    tab._search_now()
    area = window.ctl.project.areas[0]
    new = Worker(0, "Zoila Nueva", "", area.id, 5, 1, 72, 3, eligible=False)
    monkeypatch.setattr("fondo_salario.ui.forms.ask_form", lambda *a, **k: new)
    tab.add()
    (chosen,) = tab.tree.selection()
    assert tab.tree.item(chosen, "text") == "Zoila Nueva" and tab.search.get() == ""


def test_editing_with_several_workers_marked_asks_for_only_one(window, dialogs):
    tab = window.tabs[WORKERS]
    tab.tree.selection_set([str(w.id) for w in window.ctl.project.workers])
    tab.edit()
    assert "un solo trabajador" in dialogs[-1][1]


@pytest.mark.parametrize("scale", ["1:1, 1:5", "-3:1, 6:2"])
def test_a_contradictory_scale_is_refused(scale):
    from fondo_salario.ui.values import parse_bands

    with pytest.raises(ValueError, match="distinto"):
        parse_bands(scale, "Escala")
