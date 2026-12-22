"""Prepare what a GitHub release needs so that the program can update itself.

  python packaging/release.py check v0.4.0                  the tag, the program and CHANGELOG.md agree
  python packaging/release.py manifest PACKAGE.zip FOLDER   write update.json and notes.md

The notes that the user reads in «Actualizar el programa» are the section of CHANGELOG.md of that version.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fondo_salario import __version__  # noqa: E402
from fondo_salario.update.manifest import DOWNLOAD_PREFIX, parse_manifest  # noqa: E402


def notes(version: str, changelog: str) -> str:
    """The section of that version, without its title. Raises SystemExit if there is none."""
    found = re.search(rf"^## {re.escape(version)}\b[^\n]*\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
    text = found.group(1).strip() if found else ""
    if not text:
        raise SystemExit(f"CHANGELOG.md has no notes for {version}")
    return text


def plain(text: str) -> str:
    """Markdown list as the plain text shown in the program."""
    joined = re.sub(r"\n +", " ", text)
    return re.sub(r"^[-*] ", "• ", joined, flags=re.M).replace("**", "")


def check(tag: str) -> None:
    if tag != f"v{__version__}":
        raise SystemExit(f"the tag is {tag} but the program says {__version__}")
    notes(__version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


def manifest(package: Path, folder: Path) -> None:
    text = notes(__version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    content = package.read_bytes()
    data = {
        "version": __version__,
        "url": f"{DOWNLOAD_PREFIX}v{__version__}/{package.name}",
        "sha256": hashlib.sha256(content).hexdigest(),
        "size": len(content),
        "notes": plain(text),
    }
    written = json.dumps(data, ensure_ascii=False, indent=2)
    parse_manifest(written)  # the same check that the program makes
    (folder / "update.json").write_text(written + "\n", encoding="utf-8")
    (folder / "notes.md").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        check(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "manifest":
        manifest(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
