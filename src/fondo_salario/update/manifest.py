"""The `update.json` file attached to every release: what the newest version is and how to verify it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

REPOSITORY = "https://github.com/Ranta2025/fondo-salario-acuerdo-10199"
MANIFEST_URL = f"{REPOSITORY}/releases/latest/download/update.json"
RELEASES_PAGE = f"{REPOSITORY}/releases/latest"
DOWNLOAD_PREFIX = f"{REPOSITORY}/releases/download/"  # packages are accepted only from here


class ManifestError(ValueError):
    """The manifest is missing something or cannot be trusted."""


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    sha256: str
    size: int
    notes: str


def parse_version(text: str) -> tuple[int, int, int]:
    if not re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}", text):
        raise ManifestError(f"invalid version: {text!r}")
    major, minor, patch = (int(part) for part in text.split("."))
    return major, minor, patch


def is_newer(offered: str, installed: str) -> bool:
    return parse_version(offered) > parse_version(installed)


def parse_manifest(text: str) -> Release:
    try:
        data = json.loads(text)
    except ValueError:
        raise ManifestError("update.json is not valid JSON") from None
    if not isinstance(data, dict):
        raise ManifestError("update.json must be an object")
    version, url, sha256 = data.get("version"), data.get("url"), data.get("sha256")
    size, notes = data.get("size"), data.get("notes", "")
    if not isinstance(version, str):
        raise ManifestError("version")
    parse_version(version)
    name = url[len(DOWNLOAD_PREFIX) :] if isinstance(url, str) and url.startswith(DOWNLOAD_PREFIX) else ""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+\.zip", name) or ".." in name:
        raise ManifestError("url")
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ManifestError("sha256")
    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
        raise ManifestError("size")
    if not isinstance(notes, str):
        raise ManifestError("notes")
    return Release(version, url, sha256, size, notes)
