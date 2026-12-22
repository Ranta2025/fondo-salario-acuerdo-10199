"""Real HTTP against a local server: resuming, damaged files and dropped connections."""

import hashlib
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fondo_salario.update import download as module
from fondo_salario.update.download import Cancelled, UpdateError, download, fetch_release
from fondo_salario.update.manifest import DOWNLOAD_PREFIX, Release

BODY = bytes(range(256)) * 2000


class Server:
    def __init__(self):
        self.body = BODY
        self.status = 200
        self.ranges = True
        self.cut_first = 0  # bytes sent before dropping the first connection
        self.cut_always = 0  # the same in every connection
        self.seen = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                wanted = self.headers.get("Range")
                outer.seen.append(wanted)
                if len(outer.seen) > 50:
                    outer.status = 404  # a test that loops for ever must fail instead of hanging
                if outer.status != 200:
                    self.send_response(outer.status)
                    self.end_headers()
                    return
                start = int(wanted[6:-1]) if wanted and outer.ranges else 0
                if start >= len(outer.body) and start:
                    self.send_response(416)
                    self.end_headers()
                    return
                part = outer.body[start:]
                self.send_response(206 if start else 200)
                self.send_header("Content-Length", str(len(part)))
                if start:
                    total = len(outer.body)
                    self.send_header("Content-Range", f"bytes {start}-{total - 1}/{total}")
                self.end_headers()
                if outer.cut_first:
                    part, outer.cut_first = part[: outer.cut_first], 0
                if outer.cut_always:
                    part = part[: outer.cut_always]
                self.wfile.write(part)

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/x.zip"
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(module, "RETRY_SECONDS", 0)
    s = Server()
    yield s
    s.http.shutdown()
    s.http.server_close()


def release(server, body=BODY):
    return Release("0.4.0", server.url, hashlib.sha256(body).hexdigest(), len(body), "")


def test_a_verified_download_is_kept_and_reports_its_progress(server, tmp_path):
    seen = []
    path = download(release(server), tmp_path, progress=seen.append)
    assert path.read_bytes() == BODY
    assert seen[-1] == 1 and seen == sorted(seen)
    server.seen.clear()
    assert download(release(server), tmp_path) == path and server.seen == []  # not downloaded twice


def test_a_dropped_connection_goes_on_from_where_it_was(server, tmp_path):
    server.cut_first = 100_000
    assert download(release(server), tmp_path).read_bytes() == BODY
    assert server.seen == [None, "bytes=100000-"]


def test_a_later_attempt_resumes_and_a_server_without_ranges_starts_again(server, tmp_path):
    (tmp_path / "FondoSalario-0.4.0.zip.part").write_bytes(BODY[:5000])
    server.ranges = False
    assert download(release(server), tmp_path).read_bytes() == BODY


def test_a_damaged_partial_file_is_downloaded_again_from_the_start(server, tmp_path):
    (tmp_path / "FondoSalario-0.4.0.zip.part").write_bytes(b"x" * 5000)
    assert download(release(server), tmp_path).read_bytes() == BODY
    assert server.seen[-1] is None


def test_a_file_that_is_not_the_published_one_is_never_kept(server, tmp_path):
    server.body = b"z" * len(BODY)
    with pytest.raises(UpdateError, match="dañada"):
        download(release(server), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_more_bytes_than_published_are_not_written_to_the_disk(server, tmp_path):
    server.body = BODY + b"extra" * 100_000
    with pytest.raises(UpdateError, match="dañada"):
        download(release(server), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_cancelling_stops_the_download_and_keeps_what_arrived(server, tmp_path):
    stop = threading.Event()
    with pytest.raises(Cancelled):
        download(release(server), tmp_path, progress=lambda _v: stop.set(), cancelled=stop)
    (partial,) = tmp_path.iterdir()
    assert partial.suffix == ".part" and partial.stat().st_size and BODY.startswith(partial.read_bytes())


def test_cancelling_without_connection_does_not_wait_for_every_attempt(tmp_path, monkeypatch):
    stop, attempts = threading.Event(), []

    def no_connection(*_a):
        attempts.append(1)
        stop.set()
        raise ssl.SSLError("cut")

    monkeypatch.setattr(module, "_open", no_connection)
    with pytest.raises(Cancelled):
        download(Release("0.4.0", "https://x", "a" * 64, 10, ""), tmp_path, cancelled=stop)
    assert len(attempts) == 1


def test_no_connection_is_explained(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "RETRY_SECONDS", 0)
    with pytest.raises(UpdateError, match="internet"):
        fetch_release("http://127.0.0.1:9/update.json")


def test_the_latest_release_is_read_from_its_manifest(server):
    server.body = json.dumps(
        {
            "version": "0.4.0",
            "url": DOWNLOAD_PREFIX + "v0.4.0/x.zip",
            "sha256": "a" * 64,
            "size": 9,
            "notes": "",
        }
    ).encode()
    assert fetch_release(server.url).version == "0.4.0"


def test_a_release_without_manifest_is_explained(server):
    server.status = 404
    with pytest.raises(UpdateError, match="versiones publicadas"):
        fetch_release(server.url)


@pytest.mark.parametrize("ranges", [True, False])
def test_a_published_file_shorter_than_announced_ends_with_an_error(server, tmp_path, ranges):
    server.body, server.ranges = BODY[:-10], ranges
    with pytest.raises(UpdateError, match="dañada"):
        download(release(server), tmp_path)
    assert len(server.seen) == 1 and list(tmp_path.iterdir()) == []


def test_receiving_the_same_bytes_again_and_again_is_not_progress(server, tmp_path):
    server.ranges, server.cut_always = False, 70_000  # it cannot resume and always cuts at the same place
    with pytest.raises(UpdateError, match="Se cortó"):
        download(release(server), tmp_path)
    assert len(server.seen) == module.ATTEMPTS
