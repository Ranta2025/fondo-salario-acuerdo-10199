import json

import pytest

from fondo_salario.update.manifest import (
    DOWNLOAD_PREFIX,
    ManifestError,
    is_newer,
    parse_manifest,
)


def manifest(**changes):
    data = {
        "version": "0.4.0",
        "url": DOWNLOAD_PREFIX + "v0.4.0/FondoSalario-windows.zip",
        "sha256": "a" * 64,
        "size": 1234,
        "notes": "Letra más grande.",
    }
    data.update(changes)
    return json.dumps(data)


def test_a_valid_manifest_is_read():
    release = parse_manifest(manifest())
    assert (release.version, release.size, release.notes) == ("0.4.0", 1234, "Letra más grande.")


@pytest.mark.parametrize(
    "changes",
    [
        {"version": "v0.4"},
        {"version": 4},
        {"url": "https://example.com/FondoSalario-windows.zip"},
        {"url": DOWNLOAD_PREFIX.replace("https", "http") + "v0.4.0/x.zip"},
        {"url": DOWNLOAD_PREFIX + "../../../otro/x.zip"},
        {"sha256": "A" * 64},
        {"sha256": "abc"},
        {"size": 0},
        {"size": True},
        {"notes": 3},
    ],
)
def test_a_manifest_that_cannot_be_trusted_is_refused(changes):
    with pytest.raises(ManifestError):
        parse_manifest(manifest(**changes))


@pytest.mark.parametrize("text", ["", "[]", "{", "<html>"])
def test_what_is_not_a_manifest_is_refused(text):
    with pytest.raises(ManifestError):
        parse_manifest(text)


@pytest.mark.parametrize(
    ("offered", "installed", "expected"),
    [
        ("0.4.0", "0.3.9", True),
        ("0.10.0", "0.9.0", True),
        ("0.4.0", "0.4.0", False),
        ("0.3.0", "0.4.0", False),
    ],
)
def test_versions_are_compared_by_number(offered, installed, expected):
    assert is_newer(offered, installed) is expected
