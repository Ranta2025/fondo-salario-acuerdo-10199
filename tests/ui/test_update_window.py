"""The update window with a pretended GitHub: what the user sees in each case."""

import time
import tkinter as tk
from pathlib import Path

import pytest

from fondo_salario.ui import app as app_module
from fondo_salario.ui import update_window as module
from fondo_salario.update.download import Cancelled, UpdateError
from fondo_salario.update.manifest import Release

NEW = Release("99.0.0", "https://x/y.zip", "a" * 64, 11_700_000, "Letra más grande")
OLD = Release("0.0.1", "https://x/y.zip", "a" * 64, 1, "")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("FONDO_SALARIO_DATA_DIR", str(tmp_path / "datos"))
    try:
        window = app_module.App()
    except tk.TclError:
        pytest.skip("no display available")
    window.update()
    yield window
    try:
        window.destroy()
    except tk.TclError:
        pass


def wait(window, condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "it never happened"
        window.update()
        time.sleep(0.01)


def open_window(app, monkeypatch, answer):
    def fetch():
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(module, "fetch_release", fetch)
    app.show_updates()
    window = app._update_window
    wait(app, lambda: "Buscando" not in window.message.cget("text"))
    return window


def test_the_last_version_is_already_installed(app, monkeypatch):
    window = open_window(app, monkeypatch, OLD)
    assert "última versión" in window.message.cget("text") and not window.main_button.winfo_ismapped()


def test_without_internet_it_is_explained_and_can_be_tried_again(app, monkeypatch):
    window = open_window(app, monkeypatch, UpdateError("No se pudo conectar."))
    assert window.message.cget("text") == "No se pudo conectar."
    assert window.main_button.cget("text") == "Buscar de nuevo"


def test_an_unexpected_failure_does_not_show_technical_details(app, monkeypatch):
    window = open_window(app, monkeypatch, RuntimeError("boom"))
    assert window.message.cget("text") == module.UNEXPECTED


def test_from_the_source_code_it_only_offers_the_download_page(app, monkeypatch):
    window = open_window(app, monkeypatch, NEW)
    assert "99.0.0" in window.message.cget("text") and "Letra más grande" in window.notes.get("1.0", "end")
    assert window.main_button.cget("text") == "Abrir la página de descarga"
    assert "99.0.0" in app.update_button.cget("text")


def test_a_new_version_is_downloaded_and_installed(app, monkeypatch, tmp_path):
    installed, started = tmp_path / "programa", []
    installed.mkdir()
    monkeypatch.setattr(module.install, "installed_folder", lambda: installed)
    monkeypatch.setattr(
        module, "download", lambda release, folder, report, stop: report(0.5) or Path("p.zip")
    )
    monkeypatch.setattr(module.install, "unpack", lambda package, folder: folder)
    monkeypatch.setattr(module.install, "start_installer", lambda *a: started.append(a))
    monkeypatch.setattr(module.messagebox, "askokcancel", lambda *a, **k: True)
    window = open_window(app, monkeypatch, NEW)
    assert window.main_button.cget("text") == "Descargar e instalar (12 MB)"
    app.tabs["1. Parámetros"].vars["total"].set("777")
    window.main_button.invoke()
    end = time.monotonic() + 5
    while not started and time.monotonic() < end:
        app.update()
    ((new_folder, target, _program),) = started
    assert target == installed and new_folder.name == "version-99.0.0"
    assert app.store is None  # closed, with the project released and what was typed stored


def test_the_download_can_be_stopped_and_continued(app, monkeypatch, tmp_path):
    def slow(release, folder, report, stop):
        report(0.25)
        assert stop.wait(5)
        raise Cancelled

    monkeypatch.setattr(module.install, "installed_folder", lambda: tmp_path)
    monkeypatch.setattr(module, "download", slow)
    window = open_window(app, monkeypatch, NEW)
    window.main_button.invoke()
    wait(app, lambda: "25 %" in window.message.cget("text"))
    window.close()
    wait(app, lambda: window.main_button.winfo_manager() == "pack")
    assert window.winfo_exists() and window.main_button.cget("text") == "Seguir con la descarga"


def test_the_quiet_check_only_lights_the_button(app, monkeypatch):
    monkeypatch.setattr("fondo_salario.update.download.fetch_release", lambda: NEW)
    app.look_for_updates()
    wait(app, lambda: "99.0.0" in app.update_button.cget("text"))
    assert getattr(app, "_update_window", None) is None


def test_cancelling_while_it_is_being_prepared_does_not_install(app, monkeypatch, tmp_path):
    stopped = []

    def slow_unpack(package, folder):
        assert stopped[0].wait(5)
        return folder

    monkeypatch.setattr(module.install, "installed_folder", lambda: tmp_path)
    monkeypatch.setattr(module, "download", lambda _r, _f, report, stop: stopped.append(stop) or report(1.0))
    monkeypatch.setattr(module.install, "unpack", slow_unpack)
    window = open_window(app, monkeypatch, NEW)
    window.main_button.invoke()
    wait(app, lambda: "Preparando" in window.message.cget("text"))
    window.close()
    wait(app, lambda: window.main_button.winfo_manager() == "pack")
    assert window.main_button.cget("text") == "Seguir con la descarga"
