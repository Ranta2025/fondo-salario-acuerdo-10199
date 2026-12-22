import contextlib
import sqlite3
from dataclasses import replace
from decimal import Decimal as D

import pytest

from fondo_salario.domain.models import Position, Settings, Worker
from fondo_salario.persistence.sqlite_repo import AreaInUseError, ProjectStore


@pytest.fixture
def store(tmp_path):
    with ProjectStore(tmp_path / "p.fsal") as s:
        yield s


def make_worker(area_id, **kw):
    base = dict(
        id=0,
        full_name="Ana Prueba",
        national_id="00000000001",
        area_id=area_id,
        salary_group=12,
        seniority_years=5,
        days_worked=72,
        contribution=4,
    )
    base.update(kw)
    return Worker(**base)


def test_new_project_has_default_settings(store):
    project = store.load()
    assert project.settings == Settings(total_amount=D("0"))
    assert project.areas == project.positions == project.workers == []


def test_settings_roundtrip_keeps_decimals_and_bands(store):
    custom = Settings(
        total_amount=D("100344.08"),
        months_paid=2,
        weight_time=D("0.50"),
        weight_responsibility=D("0.20"),
        weight_seniority=D("0.10"),
        weight_contribution=D("0.20"),
        seniority_bands=((0, 1), (10, 5)),
    )
    store.save_settings(custom)
    assert store.load().settings == custom


def test_area_position_worker_crud(store):
    area = store.add_area("Direccion")
    assert area.id > 0 and area.order > 0
    position = store.add_position(Position(0, area.id, "Jefe", 1, 1, 0, D("6310.50"), 3))
    worker = store.add_worker(make_worker(area.id))
    project = store.load()
    assert project.areas == [area]
    assert project.positions == [position] and position.salary == D("6310.50")
    assert project.workers == [worker]

    store.update_worker(replace(worker, contribution=5, eligible=False))
    updated = store.load().workers[0]
    assert updated.contribution == 5 and updated.eligible is False

    store.update_position(replace(position, vacant=0))
    assert store.load().positions[0].vacant == 0
    store.rename_area(area.id, "Direccion General")
    assert store.load().areas[0].name == "Direccion General"

    store.delete_worker(worker.id)
    store.delete_position(position.id)
    assert store.load().workers == [] and store.load().positions == []


def test_delete_area_with_workers_is_blocked_but_cascades_positions(store):
    area = store.add_area("A")
    store.add_position(Position(0, area.id, "p", 1, 1, 0, D("1"), 1))
    worker = store.add_worker(make_worker(area.id))
    with pytest.raises(AreaInUseError):
        store.delete_area(area.id)
    store.delete_worker(worker.id)
    store.delete_area(area.id)
    project = store.load()
    assert project.areas == [] and project.positions == []


def test_reopen_persists_data_and_sets_schema_version(tmp_path):
    path = tmp_path / "p.fsal"
    with ProjectStore(path) as s:
        s.add_area("A")
    with ProjectStore(path) as s:
        assert [a.name for a in s.load().areas] == ["A"]
        assert s.schema_version == 3


def test_rejects_file_from_newer_version(tmp_path):
    import sqlite3

    path = tmp_path / "p.fsal"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 99")
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="más nueva"):
        ProjectStore(path)


def test_backup_copy_is_an_independent_project(store, tmp_path):
    store.add_area("A")
    copy = tmp_path / "copy.fsal"
    store.backup_to(copy)
    store.add_area("B")
    with ProjectStore(copy) as other:
        assert [a.name for a in other.load().areas] == ["A"]


def test_position_distribute_roundtrip(store):
    area = store.add_area("A")
    a = store.add_position(Position(0, area.id, "a", 5, 3, 1, D("1"), 1, distribute=2))
    b = store.add_position(Position(0, area.id, "b", 5, 3, 1, D("1"), 1))
    loaded = {p.id: p for p in store.load().positions}
    assert loaded[a.id].distribute == 2 and loaded[b.id].distribute is None


def test_migrates_version_1_projects(tmp_path):
    import sqlite3

    path = tmp_path / "old.fsal"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE settings (id INTEGER PRIMARY KEY CHECK (id = 1), total_amount TEXT NOT NULL,
            months_paid INTEGER NOT NULL, expected_days_per_month INTEGER NOT NULL,
            weight_time TEXT NOT NULL, weight_responsibility TEXT NOT NULL, weight_seniority TEXT NOT NULL,
            weight_contribution TEXT NOT NULL, responsibility_bands TEXT NOT NULL, seniority_bands TEXT NOT NULL);
        CREATE TABLE areas (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, sort_order INTEGER NOT NULL);
        CREATE TABLE positions (id INTEGER PRIMARY KEY AUTOINCREMENT, area_id INTEGER NOT NULL,
            name TEXT NOT NULL, approved INTEGER NOT NULL, vacant INTEGER NOT NULL, temp_vacant INTEGER NOT NULL,
            salary TEXT NOT NULL, months_unexecuted INTEGER NOT NULL);
        CREATE TABLE workers (id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL,
            national_id TEXT NOT NULL, area_id INTEGER NOT NULL, position_name TEXT NOT NULL,
            salary_group INTEGER NOT NULL, seniority_years INTEGER NOT NULL, days_worked INTEGER NOT NULL,
            contribution INTEGER NOT NULL, eligible INTEGER NOT NULL);
        INSERT INTO settings VALUES (1,'10',3,24,'0.40','0.25','0.15','0.20','[[1,1]]','[[0,1]]');
        INSERT INTO areas (name, sort_order) VALUES ('A', 1);
        INSERT INTO positions (area_id, name, approved, vacant, temp_vacant, salary, months_unexecuted)
            VALUES (1, 'p', 2, 1, 0, '100', 3);
        PRAGMA user_version = 1;
        """
    )
    conn.commit()
    conn.close()
    with ProjectStore(path) as s:
        assert s.schema_version == 3
        assert s.load().positions[0].distribute is None


# --- explicit save model ----------------------------------------------------
def test_deferred_changes_need_save(tmp_path):
    path = tmp_path / "d.fsal"
    with ProjectStore(path, autosave=False) as s:
        assert s.dirty is False
        s.add_area("A")
        assert s.dirty is True
        with ProjectStore(path) as other:  # another reader sees nothing yet
            assert other.load().areas == []
        s.save()
        assert s.dirty is False
    with ProjectStore(path) as again:
        assert [a.name for a in again.load().areas] == ["A"]


def test_discard_rolls_back_pending_changes(tmp_path):
    path = tmp_path / "d.fsal"
    with ProjectStore(path, autosave=False) as s:
        s.add_area("kept")
        s.save()
        s.add_area("dropped")
        s.discard()
        assert [a.name for a in s.load().areas] == ["kept"]
        assert s.dirty is False


def test_backup_includes_pending_changes(tmp_path):
    with ProjectStore(tmp_path / "d.fsal", autosave=False) as s:
        s.add_area("pending")
        s.backup_to(tmp_path / "copy.fsal")
        assert s.dirty is False  # the copy saved the project first
    with ProjectStore(tmp_path / "copy.fsal") as c:
        assert [a.name for a in c.load().areas] == ["pending"]


# --- schema v3: settings defaults of the new regulation ----------------------------------
def _as_version_2(path, weights, seniority_bands):
    import sqlite3

    conn = sqlite3.connect(path)
    conn.execute(
        "UPDATE settings SET weight_time=?, weight_responsibility=?, weight_seniority=?,"
        " weight_contribution=?, seniority_bands=?",
        (*weights, seniority_bands),
    )
    conn.execute("PRAGMA user_version = 2")
    conn.commit()
    conn.close()


def test_v2_projects_with_the_old_defaults_get_the_new_regulation(tmp_path):
    path = tmp_path / "v2.fsal"
    ProjectStore(path).close()
    _as_version_2(path, ("0.40", "0.25", "0.15", "0.20"), "[[0,1],[8,2],[15,3],[22,4],[29,5]]")
    with ProjectStore(path) as s:
        st = s.load().settings
        assert s.schema_version == 3
        assert (st.weight_time, st.weight_contribution) == (D("0.20"), D("0.40"))
        assert st.seniority_bands == ((0, 1), (6, 2), (11, 3), (16, 4), (21, 5))


def test_v2_projects_with_customized_values_are_left_alone(tmp_path):
    path = tmp_path / "v2.fsal"
    ProjectStore(path).close()
    _as_version_2(path, ("0.50", "0.20", "0.15", "0.15"), "[[0,1],[10,5]]")
    with ProjectStore(path) as s:
        st = s.load().settings
        assert (st.weight_time, st.weight_contribution) == (D("0.50"), D("0.15"))
        assert st.seniority_bands == ((0, 1), (10, 5))


# --- audit: atomic changes, whole-project restore, safe copies and clear errors ---------------------------
def test_a_failed_group_of_changes_leaves_nothing_behind(tmp_path):
    path = tmp_path / "p.fsal"
    with ProjectStore(path) as s:
        s.add_area("Antes")
        with pytest.raises(RuntimeError):
            with s.transaction():
                s.add_area("A medias")
                raise RuntimeError("corte de luz")
        assert [a.name for a in s.load().areas] == ["Antes"]
    with ProjectStore(path) as s:
        assert [a.name for a in s.load().areas] == ["Antes"]


def test_a_group_of_changes_is_written_with_a_single_commit(tmp_path):
    with ProjectStore(tmp_path / "p.fsal") as s:
        statements = []
        s._conn.set_trace_callback(statements.append)
        with s.transaction():
            for number in range(20):
                s.add_area(f"Área {number}")
        written = [text for text in statements if text.startswith(("COMMIT", "RELEASE"))]
        assert len([t for t in written if t.startswith("COMMIT")]) == 1
        assert len(s.load().areas) == 20


def test_grouped_changes_stay_pending_without_autosave(tmp_path):
    path = tmp_path / "p.fsal"
    with ProjectStore(path, autosave=False) as s:
        with s.transaction():
            s.add_area("Pendiente")
        assert s.dirty is True
        s.discard()
        assert s.load().areas == [] and s.dirty is False


def test_restore_puts_back_the_exact_project(store):
    area = store.add_area("Dir")
    store.add_position(Position(0, area.id, "Jefe", 2, 1, 0, D("100.50"), 3, distribute=1))
    store.add_worker(Worker(0, "Ana", "1", area.id, 12, 5, 72, 4))
    before = store.load()
    store.delete_worker(before.workers[0].id)
    store.delete_area(area.id)
    store.save_settings(Settings(total_amount=D("9")))
    store.restore(before)
    assert store.load() == before


def test_backup_replaces_an_unrelated_file_and_refuses_the_project_itself(store, tmp_path):
    store.add_area("Dir")
    target = tmp_path / "copia.fsal"
    target.write_text("esto no es un proyecto", encoding="utf-8")
    store.backup_to(target)
    with ProjectStore(target) as copy:
        assert [a.name for a in copy.load().areas] == ["Dir"]
    with pytest.raises(ValueError, match="mismo archivo"):
        store.backup_to(store.path)
    assert [a.name for a in store.load().areas] == ["Dir"]


@pytest.mark.parametrize("content", [b"hola, no soy un proyecto" * 50, None], ids=["text", "other database"])
def test_a_file_that_is_not_a_project_is_refused_in_spanish_and_left_untouched(tmp_path, content):
    path = tmp_path / "otro.fsal"
    if content is None:  # a database of some other program
        import sqlite3

        with sqlite3.connect(path) as conn:
            conn.execute("CREATE TABLE cosas (id INTEGER)")
        conn.close()
    else:
        path.write_bytes(content)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="no es un proyecto"):
        ProjectStore(path)
    assert path.read_bytes() == before


def test_a_new_project_interrupted_while_being_created_is_created_again(tmp_path):
    path = tmp_path / "p.fsal"
    path.touch()  # what a power cut leaves: the file exists but nothing was committed
    with ProjectStore(path) as s:
        assert s.load().areas == []


def test_a_database_of_another_program_with_a_table_called_workers_is_not_touched(tmp_path):
    path = tmp_path / "otra.db"
    with contextlib.closing(sqlite3.connect(path)) as other:
        other.execute("CREATE TABLE workers (name TEXT)")
        other.execute("INSERT INTO workers VALUES ('de otro programa')")
        other.commit()
    with pytest.raises(ValueError):
        ProjectStore(path)
    with contextlib.closing(sqlite3.connect(path)) as other:
        assert other.execute("SELECT name FROM workers").fetchall() == [("de otro programa",)]


def test_the_real_reason_is_told_when_sqlite_ends_the_transaction_by_itself(tmp_path):
    with ProjectStore(tmp_path / "p.fsal") as s:
        with pytest.raises(sqlite3.OperationalError, match="disk is full"):
            with s.transaction():
                s.add_area("Una")
                s._conn.execute("ROLLBACK")  # what SQLite does on a full disk
                raise sqlite3.OperationalError("database or disk is full")
        s.add_area("Otra")
        assert [a.name for a in s.load().areas] == ["Otra"]


def test_a_group_that_changes_nothing_leaves_nothing_to_save(tmp_path):
    with ProjectStore(tmp_path / "p.fsal", autosave=False) as s:
        with s.transaction():
            s.load()
        assert s.dirty is False
