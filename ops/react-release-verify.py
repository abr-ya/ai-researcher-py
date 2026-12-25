#!/usr/bin/env python3
"""Verify a published React demo release over HTTPS.

Run after the staged publication switched the demo `current` pointer. The
checks are bounded in time and size and never send a credential:

  1. the login page is reachable;
  2. the served /demo/manifest.json is never cached and its `source_sha`
     equals the requested commit;
  3. every asset the login page references resolves;
  4. an unauthorized call to the protected /api/demo/v1/session gateway is
     rejected with the demo session error — not a success and not the
     API-key error of an unproxied API.

The result is printed as one JSON object on stdout; the exit code is 0 only
when every check passed, so a failed verification stays visible.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime

SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
LOGIN_PAGE_BYTES = 512 * 1024
MANIFEST_BYTES = 64 * 1024
ASSET_BYTES = 4 * 1024 * 1024
ASSET_PATTERN = re.compile(
    r"""(?:src|href)=["'](/demo/assets/[^"']+)["']"""
)
SESSION_PATH = "/api/demo/v1/session"
SESSION_ERROR_MESSAGE = "Invalid or missing demo session"
UNAUTHORIZED_CODE = "unauthorized"


def fail(message: str, result: dict | None = None) -> int:
    if result is not None:
        print(json.dumps(result, sort_keys=True))
    print(f"react-release-verify: {message}", file=sys.stderr)
    return 1


def _fetch(url: str, timeout: float, limit: int) -> tuple[int, dict, bytes]:
    """Fetch one URL with a bounded deadline and response size.

    A 4xx/5xx answer is an observable response, not an exception: the caller
    checks the status. The opener bypasses every proxy: the verification talks
    to the deployment host directly and must never depend on a proxy
    environment.
    """
    request = urllib.request.Request(url, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        status = exc.code
        headers = {key.lower(): value for key, value in exc.headers.items()}
        body = exc.read(limit + 1)
        exc.close()
    else:
        with response:
            status = response.status
            headers = {key.lower(): value for key, value in response.headers.items()}
            body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError(f"the response of {url} exceeds the size limit")
    return status, headers, body


def _fetch_json(url: str, timeout: float, limit: int) -> tuple[int, dict, object]:
    status, headers, body = _fetch(url, timeout, limit)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"the response of {url} is not valid JSON: {exc}") from exc
    return status, headers, payload


def verify(args: argparse.Namespace) -> int:
    base = args.base_url.rstrip("/")
    result: dict = {
        "base_url": base,
        "requested_sha": args.sha,
        "served_sha": None,
        "login_ok": False,
        "manifest_status": None,
        "manifest_ok": False,
        "manifest_uncached": False,
        "assets_checked": 0,
        "assets_ok": 0,
        "gateway_status": None,
        "gateway_ok": False,
    }

    # 1. The login page must answer.
    login_html = ""
    try:
        status, _, body = _fetch(f"{base}/demo/login/", args.timeout, LOGIN_PAGE_BYTES)
        result["login_ok"] = status == 200
        if result["login_ok"]:
            login_html = body.decode("utf-8", errors="replace")
    except Exception as exc:
        return fail(f"the login page check failed: {exc}", result)
    if not result["login_ok"]:
        return fail("the login page is not reachable", result)

    # 2. The served manifest is the public version identity.
    try:
        status, headers, manifest = _fetch_json(
            f"{base}/demo/manifest.json", args.timeout, MANIFEST_BYTES
        )
    except Exception as exc:
        return fail(f"the manifest check failed: {exc}", result)
    result["manifest_status"] = status
    result["manifest_uncached"] = "no-store" in headers.get("cache-control", "")
    if status != 200 or not isinstance(manifest, dict):
        return fail("the served manifest is missing or not a JSON object", result)
    if not result["manifest_uncached"]:
        return fail(
            "the served manifest is cacheable; expected Cache-Control: no-store", result
        )
    served_sha = manifest.get("source_sha")
    result["served_sha"] = served_sha if isinstance(served_sha, str) else None
    if not isinstance(served_sha, str) or not SHA_PATTERN.fullmatch(served_sha):
        return fail("the served manifest has no valid source_sha", result)
    result["manifest_ok"] = served_sha == args.sha
    if not result["manifest_ok"]:
        return fail(
            f"the served source_sha {served_sha} does not equal the requested {args.sha}",
            result,
        )

    # 3. Every referenced asset resolves.
    assets = list(dict.fromkeys(ASSET_PATTERN.findall(login_html)))
    if not assets:
        return fail("the login page references no demo asset", result)
    if len(assets) > args.max_assets:
        return fail(
            f"the login page references {len(assets)} assets; "
            f"the verification limit is {args.max_assets}",
            result,
        )
    failed_assets: list[str] = []
    for asset in assets:
        result["assets_checked"] += 1
        try:
            status, _, _ = _fetch(f"{base}{asset}", args.timeout, ASSET_BYTES)
        except Exception as exc:
            failed_assets.append(f"{asset}: {exc}")
            continue
        if status != 200:
            failed_assets.append(f"{asset} answered {status}")
            continue
        result["assets_ok"] += 1
    if failed_assets:
        return fail(
            "the referenced asset check failed: " + "; ".join(failed_assets),
            result,
        )

    # 4. The protected gateway rejects an unauthorized session call.
    request = urllib.request.Request(
        f"{base}{SESSION_PATH}",
        method="GET",
        headers={"Accept": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=args.timeout) as response:
            result["gateway_status"] = response.status
            body = response.read(MANIFEST_BYTES)
    except urllib.error.HTTPError as exc:
        result["gateway_status"] = exc.code
        body = exc.read(MANIFEST_BYTES)
    except Exception as exc:
        return fail(f"the gateway probe failed: {exc}", result)
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return fail("the gateway rejection is not the JSON error contract", result)
    error = payload.get("error") if isinstance(payload, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    result["gateway_ok"] = (
        result["gateway_status"] == 401
        and code == UNAUTHORIZED_CODE
        and message == SESSION_ERROR_MESSAGE
    )
    if not result["gateway_ok"]:
        return fail(
            f"the unauthorized session call answered {result['gateway_status']} "
            f"with code={code!r}, message={message!r}; expected 401 with the demo "
            "session error",
            result,
        )

    result["verified_utc"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(json.dumps(result, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url", required=True, help="public base URL of the deployment"
    )
    parser.add_argument("--sha", required=True, help="requested full 40-hex commit SHA")
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="bounded deadline of one HTTP check in seconds (default 15)",
    )
    parser.add_argument(
        "--max-assets",
        type=int,
        default=10,
        help="maximum number of referenced assets to verify (default 10)",
    )
    args = parser.parse_args(argv)

    if not SHA_PATTERN.fullmatch(args.sha):
        return fail("the requested SHA must be 40 lowercase hexadecimal characters")
    if not (1.0 <= args.timeout <= 60.0):
        return fail("the per-check timeout must be between 1 and 60 seconds")
    if not (1 <= args.max_assets <= 50):
        return fail("the asset limit must be between 1 and 50")
    base = args.base_url.rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9._:-]+(/)?", base) and not re.fullmatch(
        r"http://(127\.0\.0\.1|localhost)(:[0-9]{1,5})(/)?", base
    ):
        return fail(
            "the base URL must be an https:// origin (or a loopback http:// origin "
            "for disposable checks)"
        )

    return verify(args)


if __name__ == "__main__":
    sys.exit(main())
