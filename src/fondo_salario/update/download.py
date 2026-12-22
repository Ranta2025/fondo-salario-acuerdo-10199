"""Ask GitHub for the newest release and download it: resumable, and kept only if its SHA-256 matches."""

from __future__ import annotations

import hashlib
import http.client
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from fondo_salario.update.manifest import MANIFEST_URL, ManifestError, Release, parse_manifest

ATTEMPTS = 4  # in a row without receiving anything new
RETRY_SECONDS = 2.0
TIMEOUT = 30
CHUNK = 64 * 1024
MANIFEST_LIMIT = 256 * 1024

CUTS = (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, ssl.SSLError)

NO_CONNECTION = "No se pudo conectar. Compruebe que tiene internet e inténtelo de nuevo."
DAMAGED = "La descarga llegó dañada. Inténtelo de nuevo."


class UpdateError(Exception):
    """A failure with a message that can be shown to the user."""


class Cancelled(Exception):
    """The user stopped the download."""


class _SecureRedirects(urllib.request.HTTPRedirectHandler):
    """GitHub redirects downloads to its file servers; never follow one that leaves HTTPS."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.full_url.startswith("https:") and not newurl.startswith("https:"):
            raise UpdateError("No se pudo conectar de forma segura.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    try:  # Windows only lists the root certificates it has already used; certifi brings all of them
        import certifi

        context.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return context


def _open(url: str, headers: dict[str, str] | None = None):
    opener = urllib.request.build_opener(_SecureRedirects, urllib.request.HTTPSHandler(context=_context()))
    request = urllib.request.Request(url, headers={"User-Agent": "FondoSalario", **(headers or {})})
    return opener.open(request, timeout=TIMEOUT)


def fetch_release(url: str = MANIFEST_URL) -> Release:
    """The newest published release. Raises UpdateError with an explanation for the user."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with _open(url) as response:
                return parse_manifest(response.read(MANIFEST_LIMIT).decode("utf-8"))
        except urllib.error.HTTPError as error:
            error.close()
            if error.code == 404:
                raise UpdateError("Todavía no hay versiones publicadas para actualizar.") from None
            if attempt == ATTEMPTS:
                raise UpdateError("GitHub no responde ahora. Inténtelo más tarde.") from None
        except (ManifestError, UnicodeDecodeError):
            raise UpdateError("La información de la versión nueva no es válida.") from None
        except (OSError, http.client.HTTPException):
            if attempt == ATTEMPTS:
                raise UpdateError(NO_CONNECTION) from None
        time.sleep(RETRY_SECONDS)
    raise UpdateError(NO_CONNECTION)


def _is_expected(path: Path, sha256: str) -> bool:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest() == sha256


def download(
    release: Release,
    folder: Path,
    progress: Callable[[float], None] = lambda _value: None,
    cancelled: threading.Event | None = None,
) -> Path:
    """Download the package into `folder` and return its path once its SHA-256 has been verified.

    What arrives is kept in a `.part` file: after a cut (or in a later attempt) the download goes on from
    there. A package that is not exactly the published one is deleted.
    """
    target = folder / f"FondoSalario-{release.version}.zip"
    partial = target.with_name(target.name + ".part")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if _is_expected(target, release.sha256):
                progress(1.0)
                return target
            target.unlink()
        resumed = _receive(release, partial, progress, cancelled)
        if resumed and not _is_expected(partial, release.sha256):
            partial.unlink()  # what was left from another attempt was damaged: once more, from the start
            _receive(release, partial, progress, cancelled)
        if not _is_expected(partial, release.sha256):
            partial.unlink()
            raise UpdateError(DAMAGED)
        os.replace(partial, target)
    except OSError:
        raise UpdateError("No se pudo guardar la descarga. Compruebe que hay espacio en el disco.") from None
    progress(1.0)
    return target


def _read(response) -> bytes:
    try:
        return response.read(CHUNK)
    except OSError as error:  # told apart from a failure writing the file, which is also an OSError
        raise ConnectionError(str(error)) from error


def _announced_size(response) -> int | None:
    """Size of the whole file according to the server; None if it does not say."""
    if response.status == 206:
        total = (response.headers.get("Content-Range") or "").rpartition("/")[2]
    else:
        total = response.headers.get("Content-Length") or ""
    return int(total) if total.isdigit() else None


def _receive(
    release: Release, partial: Path, progress: Callable[[float], None], cancelled: threading.Event | None
) -> bool:
    """Fill `partial` up to the published size. True when part of it came from an earlier connection."""
    size = partial.stat().st_size if partial.exists() else 0
    if size > release.size:
        partial.unlink()
        size = 0
    resumed = size > 0
    farthest = size  # receiving again what had already arrived is not progress
    failures = 0
    while size < release.size:
        if cancelled is not None and cancelled.is_set():
            raise Cancelled
        try:
            with _open(release.url, {"Range": f"bytes={size}-"} if size else None) as response:
                if size and response.status != 206:
                    size = 0  # the server cannot resume: start again
                if _announced_size(response) not in (None, release.size):
                    partial.unlink(missing_ok=True)
                    raise UpdateError(DAMAGED)  # not the published file: asking again would not change it
                with partial.open("ab" if size else "wb") as file:
                    while chunk := _read(response):
                        if cancelled is not None and cancelled.is_set():
                            raise Cancelled
                        size += len(chunk)
                        if size > release.size:
                            break
                        file.write(chunk)
                        if size > farthest:
                            farthest, failures = size, 0
                        progress(min(size / release.size, 0.99))
        except urllib.error.HTTPError as error:
            error.close()
            if error.code == 416:
                partial.unlink(missing_ok=True)
                size = 0
            elif error.code < 500 and error.code != 429:
                raise UpdateError(f"GitHub no entregó la descarga (error {error.code}).") from None
        except (
            urllib.error.URLError,
            http.client.HTTPException,
            TimeoutError,
            ConnectionError,
            ssl.SSLError,
        ):
            pass  # a cut: what arrived is in the file
        if size > release.size:
            partial.unlink(missing_ok=True)
            raise UpdateError(DAMAGED)
        size = partial.stat().st_size if partial.exists() else 0
        if size < release.size:
            failures += 1
            if failures >= ATTEMPTS:
                raise UpdateError(
                    "Se cortó la descarga. Pulse otra vez el botón y seguirá desde donde quedó."
                    if size
                    else NO_CONNECTION
                )
            resumed = True
            if cancelled is not None:
                cancelled.wait(RETRY_SECONDS)
            else:
                time.sleep(RETRY_SECONDS)
    return resumed
