import os
import subprocess
import sys
import zipfile

import pytest

from fondo_salario.update import install as module
from fondo_salario.update.download import UpdateError
from fondo_salario.update.install import apply_update, can_write, unpack, wait_for_exit

EXE = "FondoSalario.exe"


def package(folder, mark):
    (folder / "_internal" / "sub").mkdir(parents=True)
    (folder / EXE).write_text(f"exe {mark}")
    (folder / "_internal" / "sub" / "lib.dll").write_text(f"dll {mark}")
    (folder / "LEEME.txt").write_text(f"leeme {mark}")
    return folder


@pytest.fixture
def folders(tmp_path):
    installed = package(tmp_path / "instalado", "viejo")
    (installed / "_internal" / "sobra.dll").write_text("de la version vieja")
    (installed / "fondo-de-salario.fsal").write_text("datos de la abuela")
    return package(tmp_path / "nuevo", "nuevo"), installed


def content(folder):
    return {str(p.relative_to(folder)): p.read_text() for p in folder.rglob("*") if p.is_file()}


def test_the_new_version_replaces_the_program_and_keeps_the_users_files(folders):
    new, installed = folders
    apply_update(new, installed, EXE)
    assert content(installed) == {**content(new), "fondo-de-salario.fsal": "datos de la abuela"}


def test_a_failure_in_the_middle_leaves_the_previous_version_as_it_was(folders, monkeypatch):
    new, installed = folders
    before = content(installed)
    real = module._copy

    def fail_on_last(source, target):
        if source.name == "_internal":
            real(source, target)
            raise OSError("disco lleno")
        real(source, target)

    monkeypatch.setattr(module, "_copy", fail_on_last)
    with pytest.raises(OSError):
        apply_update(new, installed, EXE)
    assert content(installed) == before


def test_a_renamed_program_keeps_its_name(folders):
    new, installed = folders
    (installed / EXE).rename(installed / "Salario.exe")
    apply_update(new, installed, "Salario.exe")
    assert (installed / "Salario.exe").read_text() == "exe nuevo" and not (installed / EXE).exists()


def test_a_file_that_is_busy_for_a_moment_is_tried_again(folders, monkeypatch):
    new, installed = folders
    real, failures = os.rename, [PermissionError("en uso"), PermissionError("en uso")]

    def busy(source, target):
        if failures:
            raise failures.pop()
        real(source, target)

    monkeypatch.setattr(module.os, "rename", busy)
    monkeypatch.setattr(module, "RETRY_SECONDS", 0)
    apply_update(new, installed, EXE)
    assert (installed / EXE).read_text() == "exe nuevo"


def test_leftovers_of_an_interrupted_update_are_put_back(folders, monkeypatch):
    new, installed = folders
    before = content(installed)
    backup = installed / module.BACKUP_NAME  # power cut right after moving the old program away
    backup.mkdir()
    (installed / EXE).rename(backup / EXE)
    real = module._copy
    monkeypatch.setattr(module, "_copy", lambda *_a: (_ for _ in ()).throw(OSError("disco lleno")))
    with pytest.raises(OSError):
        apply_update(new, installed, EXE)
    assert content(installed) == before
    monkeypatch.setattr(module, "_copy", real)
    apply_update(new, installed, EXE)
    assert (installed / EXE).read_text() == "exe nuevo" and not backup.exists()


def test_going_back_also_removes_what_the_old_version_did_not_have(folders, monkeypatch):
    new, installed = folders
    (new / "nuevo.txt").write_text("x")
    before, real = content(installed), os.rename

    def fail_at_the_end(source, target):
        if module.INCOMING_NAME in str(source) and len(list(source.parent.iterdir())) == 1:
            raise OSError("disco lleno")
        real(source, target)

    monkeypatch.setattr(module.os, "rename", fail_at_the_end)
    with pytest.raises(OSError):
        apply_update(new, installed, EXE)
    assert content(installed) == before


def test_a_backup_that_could_not_be_deleted_is_never_put_back(folders, monkeypatch, tmp_path):
    new, installed = folders
    real = module.shutil.rmtree
    monkeypatch.setattr(module.shutil, "rmtree", lambda path, **k: None if k else real(path))
    apply_update(new, installed, EXE)  # the antivirus kept the old files: they are still there
    monkeypatch.setattr(module.shutil, "rmtree", real)
    newer = package(tmp_path / "tercera", "tercera")
    monkeypatch.setattr(module, "_copy", lambda *_a: (_ for _ in ()).throw(OSError("disco lleno")))
    with pytest.raises(OSError):
        apply_update(newer, installed, EXE)
    assert (installed / EXE).read_text() == "exe nuevo"
    assert not [p.name for p in installed.glob(".version-*")]


def make_zip(path, names):
    with zipfile.ZipFile(path, "w") as z:
        for name in names:
            z.writestr(name, "x")
    return path


def test_the_downloaded_package_is_unpacked(tmp_path):
    source = make_zip(tmp_path / "a.zip", ["FondoSalario/FondoSalario.exe", "FondoSalario/_internal/a.dll"])
    folder = unpack(source, tmp_path / "listo")
    assert (folder / EXE).is_file() and (folder / "_internal" / "a.dll").is_file()


@pytest.mark.parametrize(
    "names",
    [
        ["FondoSalario/FondoSalario.exe", "FondoSalario/_internal/a", "../fuera.txt"],
        ["FondoSalario/FondoSalario.exe", "FondoSalario/_internal/a", "FondoSalario/../../fuera.txt"],
        ["FondoSalario/FondoSalario.exe", "FondoSalario/_internal/a", "/fuera.txt"],
        ["FondoSalario/FondoSalario.exe", "FondoSalario/_internal/a", "FondoSalario\\..\\..\\fuera.txt"],
        ["FondoSalario/FondoSalario.exe"],
        ["Otro/FondoSalario.exe", "Otro/_internal/a"],
    ],
)
def test_a_package_with_an_unexpected_structure_is_refused(tmp_path, names):
    with pytest.raises(UpdateError):
        unpack(make_zip(tmp_path / "a.zip", names), tmp_path / "listo")
    assert not (tmp_path / "fuera.txt").exists() and not (tmp_path / "listo").exists()


def test_a_file_that_is_not_a_zip_is_refused(tmp_path):
    (tmp_path / "a.zip").write_text("no")
    with pytest.raises(UpdateError):
        unpack(tmp_path / "a.zip", tmp_path / "listo")


def test_waits_for_the_running_program_to_close():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert wait_for_exit(child.pid, 0.2) is False
    finally:
        child.kill()
        child.wait()
    assert wait_for_exit(child.pid, 5) is True


def test_a_folder_where_nothing_can_be_written_is_detected(tmp_path):
    assert can_write(tmp_path) is True and list(tmp_path.iterdir()) == []
    assert can_write(tmp_path / "no-existe") is False


def test_a_file_that_stays_busy_puts_the_previous_version_back(folders, monkeypatch):
    new, installed = folders
    before = content(installed)
    real = os.rename

    def busy(source, target):
        if installed / "_internal" == source:  # some program keeps the libraries open
            raise PermissionError("en uso")
        real(source, target)

    monkeypatch.setattr(module.os, "rename", busy)
    monkeypatch.setattr(module, "RETRY_SECONDS", 0)
    with pytest.raises(PermissionError):
        apply_update(new, installed, EXE)
    assert content(installed) == before
