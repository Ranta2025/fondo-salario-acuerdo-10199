"""The release script: what it writes is what the program accepts."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from fondo_salario import __version__
from fondo_salario.update.manifest import parse_manifest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def release():
    spec = importlib.util.spec_from_file_location("release_script", ROOT / "packaging" / "release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_current_version_can_be_released(release, tmp_path):
    package = tmp_path / "FondoSalario-windows.zip"
    package.write_bytes(b"package")
    release.check(f"v{__version__}")
    release.manifest(package, tmp_path)
    offered = parse_manifest((tmp_path / "update.json").read_text(encoding="utf-8"))
    assert offered.version == __version__ and offered.size == 7
    assert offered.sha256 == hashlib.sha256(b"package").hexdigest()
    assert offered.url.endswith(f"/v{__version__}/FondoSalario-windows.zip")
    assert offered.notes.startswith("• ") and "**" not in offered.notes
    assert (tmp_path / "notes.md").read_text(encoding="utf-8").startswith("- ")
    assert json.loads((tmp_path / "update.json").read_text(encoding="utf-8"))["version"] == __version__


def test_a_tag_that_is_not_the_version_is_refused(release):
    with pytest.raises(SystemExit, match="the tag is v0.0.1"):
        release.check("v0.0.1")


def test_only_the_notes_of_that_version_are_used(release):
    changelog = "# Cambios\n\n## 1.1.0 (hoy)\n\n- Uno\n  sigue\n- Dos\n\n## 1.0.0\n\n- Viejo\n"
    assert release.notes("1.1.0", changelog) == "- Uno\n  sigue\n- Dos"
    assert release.plain(release.notes("1.1.0", changelog)) == "• Uno sigue\n• Dos"
    assert release.notes("1.0.0", changelog) == "- Viejo"
    with pytest.raises(SystemExit, match="no notes for 1.2.0"):
        release.notes("1.2.0", changelog)
    with pytest.raises(SystemExit, match="no notes"):
        release.notes("1.1.0", "## 1.1.0-beta\n\n- Prueba\n")


def test_an_older_version_is_never_marked_as_the_latest(release):
    assert release.is_latest("v0.10.0", ["v0.9.0", "v0.2.1"]) and release.is_latest("v0.4.0", [])
    assert not release.is_latest("v0.3.0", ["v0.4.0"])
    assert release.is_latest("v0.4.0", ["prueba", "v0.3.0"])
