"""Disposable HTTPS-verification checks for the published React demo.

`ops/react-release-verify.py` is exercised against a loopback stub server, so
no real host, credential or certificate is involved. The success, failure and
missing-version behaviors are covered: a wrong or absent served manifest, a
cacheable manifest, a broken asset, an open or misrouted gateway, and the
argument validation that runs before any request.
"""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "ops" / "react-release-verify.py"
SHA = "a" * 40
OTHER_SHA = "b" * 40
LOGIN_HTML = (
    b'<!doctype html><script src="/demo/assets/app.js"></script>'
    b'<link rel="stylesheet" href="/demo/assets/app.css">'
)
SESSION_ERROR = json.dumps(
    {"error": {"code": "unauthorized", "message": "Invalid or missing demo session"}}
).encode("utf-8")
API_KEY_ERROR = json.dumps(
    {"error": {"code": "unauthorized", "message": "Invalid or missing API key"}}
).encode("utf-8")


def _serve(routes: dict[str, tuple[int, dict[str, str], bytes]]):
    class StubHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, headers, body = routes.get(
                self.path, (404, {}, b'{"error": "missing"}')
            )
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


@pytest.fixture
def successful_release():
    routes = {
        "/demo/login/": (200, {}, LOGIN_HTML),
        "/demo/manifest.json": (
            200,
            {"Cache-Control": "no-store"},
            json.dumps(
                {"source_sha": SHA, "published_at": "2026-12-25T00:00:00Z"}
            ).encode("utf-8"),
        ),
        "/demo/assets/app.js": (200, {}, b"console.log('demo');"),
        "/demo/assets/app.css": (200, {}, b"body{}"),
        "/api/demo/v1/session": (401, {}, SESSION_ERROR),
    }
    server, base_url = _serve(routes)
    yield base_url
    server.shutdown()
    server.server_close()


def _run(base_url: str, sha: str = SHA, *extra: str):
    return subprocess.run(
        [sys.executable, str(VERIFY), "--base-url", base_url, "--sha", sha, *extra],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _payload(result) -> dict:
    return json.loads(result.stdout)


def test_a_successful_release_passes_every_check(successful_release):
    result = _run(successful_release)

    assert result.returncode == 0, result.stderr
    payload = _payload(result)
    assert payload["requested_sha"] == SHA
    assert payload["served_sha"] == SHA
    assert payload["login_ok"] is True
    assert payload["manifest_ok"] is True
    assert payload["manifest_uncached"] is True
    assert payload["assets_checked"] == 2
    assert payload["assets_ok"] == 2
    assert payload["gateway_status"] == 401
    assert payload["gateway_ok"] is True
    assert payload["verified_utc"].endswith("Z")


def test_a_wrong_served_version_fails_visibly(successful_release):
    result = _run(successful_release, sha=OTHER_SHA)

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["requested_sha"] == OTHER_SHA
    assert payload["served_sha"] == SHA
    assert payload["manifest_ok"] is False
    assert "does not equal the requested" in result.stderr


def test_a_missing_served_manifest_fails_visibly():
    routes = {
        "/demo/login/": (200, {}, LOGIN_HTML),
        "/demo/assets/app.js": (200, {}, b"console.log('demo');"),
        "/demo/assets/app.css": (200, {}, b"body{}"),
    }
    server, base_url = _serve(routes)
    try:
        result = _run(base_url)
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["manifest_status"] == 404
    assert payload["served_sha"] is None
    assert payload["manifest_ok"] is False


def test_a_cacheable_served_manifest_fails_visibly():
    routes = {
        "/demo/login/": (200, {}, LOGIN_HTML),
        "/demo/manifest.json": (
            200,
            {},
            json.dumps({"source_sha": SHA}).encode("utf-8"),
        ),
        "/demo/assets/app.js": (200, {}, b"console.log('demo');"),
        "/demo/assets/app.css": (200, {}, b"body{}"),
        "/api/demo/v1/session": (401, {}, SESSION_ERROR),
    }
    server, base_url = _serve(routes)
    try:
        result = _run(base_url)
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["manifest_uncached"] is False
    assert "cacheable" in result.stderr


@pytest.mark.parametrize(
    ("status", "body", "detail"),
    [
        (200, b'{"ok": true}', "answered 200"),
        (401, API_KEY_ERROR, "API key"),
    ],
)
def test_an_open_or_misrouted_gateway_fails_visibly(status, body, detail):
    # The same successful routes, but with a broken gateway probe.
    routes = {
        "/demo/login/": (200, {}, LOGIN_HTML),
        "/demo/manifest.json": (
            200,
            {"Cache-Control": "no-store"},
            json.dumps({"source_sha": SHA}).encode("utf-8"),
        ),
        "/demo/assets/app.js": (200, {}, b"console.log('demo');"),
        "/demo/assets/app.css": (200, {}, b"body{}"),
        "/api/demo/v1/session": (status, {}, body),
    }
    server, base_url = _serve(routes)
    try:
        result = _run(base_url)
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["gateway_ok"] is False
    assert detail in result.stderr


def test_a_broken_asset_fails_visibly():
    routes = {
        "/demo/login/": (200, {}, LOGIN_HTML),
        "/demo/manifest.json": (
            200,
            {"Cache-Control": "no-store"},
            json.dumps({"source_sha": SHA}).encode("utf-8"),
        ),
        "/demo/assets/app.js": (404, {}, b""),
        "/demo/assets/app.css": (200, {}, b"body{}"),
        "/api/demo/v1/session": (401, {}, SESSION_ERROR),
    }
    server, base_url = _serve(routes)
    try:
        result = _run(base_url)
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["assets_checked"] == 2
    assert payload["assets_ok"] == 1
    assert "app.js" in result.stderr


def test_an_asset_reference_beyond_the_limit_fails_visibly():
    html = LOGIN_HTML + b"".join(
        f'<script src="/demo/assets/extra-{index}.js"></script>'.encode()
        for index in range(11)
    )
    routes = {
        "/demo/login/": (200, {}, html),
        "/demo/manifest.json": (
            200,
            {"Cache-Control": "no-store"},
            json.dumps({"source_sha": SHA}).encode("utf-8"),
        ),
        "/api/demo/v1/session": (401, {}, SESSION_ERROR),
    }
    server, base_url = _serve(routes)
    try:
        result = _run(base_url, SHA, "--max-assets", "10")
    finally:
        server.shutdown()
        server.server_close()

    assert result.returncode == 1
    assert "verification limit" in result.stderr


@pytest.mark.parametrize(
    ("sha", "base_url"),
    [
        ("abc", "https://31.187.73.201.sslip.io"),
        (SHA.upper(), "https://31.187.73.201.sslip.io"),
        (SHA, "http://example.invalid"),
        (SHA, "ftp://31.187.73.201.sslip.io"),
        (SHA, "https:///no-host"),
    ],
)
def test_invalid_arguments_are_refused_before_any_request(sha, base_url):
    result = _run(base_url, sha=sha)

    assert result.returncode == 1
    assert "react-release-verify:" in result.stderr
    assert result.stdout.strip() == ""


def test_an_unreachable_login_page_fails_visibly():
    free_port_server, _ = _serve({})
    port = free_port_server.server_address[1]
    free_port_server.shutdown()
    free_port_server.server_close()

    result = _run(f"http://127.0.0.1:{port}")

    assert result.returncode == 1
    payload = _payload(result)
    assert payload["login_ok"] is False
    assert "login page check failed" in result.stderr
