"""Checks for the sealed React artifact packer and verifier."""

import gzip
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ops" / "react-artifact.py"
SHA = "a" * 40
OTHER_SHA = "b" * 40


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )


def _make_dist(base: Path, content: str = "v1") -> Path:
    dist = base / "demo" / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text(
        f'<!doctype html><script src="/demo/assets/app.js"></script><p>{content}</p>\n',
        encoding="utf-8",
    )
    (assets / "app.js").write_text(f'console.log("{content}");\n', encoding="utf-8")
    return dist


def _pack(
    tmp_path: Path,
    *,
    sha: str = SHA,
    dist: Path | None = None,
) -> tuple[Path, Path, dict[str, str], subprocess.CompletedProcess[str]]:
    dist = dist or _make_dist(tmp_path)
    output = tmp_path / "artifact"
    github_output = tmp_path / "github-output"
    result = _run(
        "pack",
        "--dist",
        str(dist),
        "--sha",
        sha,
        "--output-dir",
        str(output),
        "--node-version",
        "v24.0.0",
        "--npm-version",
        "11.0.0",
        "--github-output",
        str(github_output),
    )
    outputs: dict[str, str] = {}
    if github_output.exists():
        for line in github_output.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            outputs[key] = value
    return output, github_output, outputs, result


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify(
    archive: Path,
    *,
    sha: str = SHA,
    checksum: str | None = None,
    size: int | None = None,
) -> subprocess.CompletedProcess[str]:
    checksum = checksum if checksum is not None else _digest(archive)
    arguments = [
        "verify",
        "--archive",
        str(archive),
        "--sha",
        sha,
        "--checksum",
        checksum,
    ]
    if size is not None:
        arguments.extend(["--bytes", str(size)])
    return _run(*arguments)


def _write_tar(path: Path, entries: list[tuple[str, bytes | str, str]]) -> str:
    with (
        path.open("wb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w") as tar,
    ):
        for name, payload, kind in entries:
            info = tarfile.TarInfo(name)
            if kind == "file":
                data = payload.encode("utf-8") if isinstance(payload, str) else payload
                info.size = len(data)
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))
            elif kind == "dir":
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                tar.addfile(info)
            elif kind == "symlink":
                info.type = tarfile.SYMTYPE
                info.linkname = str(payload)
                tar.addfile(info)
            elif kind == "hardlink":
                info.type = tarfile.LNKTYPE
                info.linkname = str(payload)
                tar.addfile(info)
            elif kind == "fifo":
                info.type = tarfile.FIFOTYPE
                tar.addfile(info)
            else:
                raise AssertionError(kind)
    return _digest(path)


def _manifest(sha: str = SHA) -> str:
    return json.dumps(
        {"schema": 1, "source_sha": sha, "build": {"node_version": "v24.0.0"}}
    )


def test_pack_creates_sealed_archive_manifest_checksum_and_workflow_outputs(tmp_path):
    output, _, outputs, result = _pack(tmp_path)

    assert result.returncode == 0, result.stderr
    archive = output / "react-artifact.tar.gz"
    sidecar = output / "react-artifact.tar.gz.sha256"
    assert archive.is_file()
    digest = _digest(archive)
    assert sidecar.read_text(encoding="utf-8") == f"{digest}  react-artifact.tar.gz\n"
    assert outputs["archive"] == str(archive)
    assert outputs["sha256"] == digest
    assert outputs["bytes"] == str(archive.stat().st_size)
    summary = json.loads(result.stdout)
    assert summary["sha256"] == digest
    assert summary["source_sha"] == SHA

    with tarfile.open(archive, "r:gz") as tar:
        names = set(tar.getnames())
        assert {"manifest.json", "index.html", "assets", "assets/app.js"} <= names
        manifest = json.load(tar.extractfile("manifest.json"))
    assert manifest == {
        "schema": 1,
        "source_sha": SHA,
        "build": {"node_version": "v24.0.0", "npm_version": "11.0.0"},
    }

    verified = _verify(archive, size=archive.stat().st_size)
    assert verified.returncode == 0, verified.stderr
    assert json.loads(verified.stdout)["source_sha"] == SHA


def test_pack_is_deterministic_for_identical_inputs(tmp_path):
    first_dist = _make_dist(tmp_path / "one")
    second_dist = _make_dist(tmp_path / "two")
    first, _, _, first_result = _pack(tmp_path / "a", dist=first_dist)
    second, _, _, second_result = _pack(tmp_path / "b", dist=second_dist)

    assert first_result.returncode == 0, first_result.stderr
    assert second_result.returncode == 0, second_result.stderr
    assert _digest(first / "react-artifact.tar.gz") == _digest(second / "react-artifact.tar.gz")


def test_pack_refuses_a_missing_dist_or_bad_source_sha(tmp_path):
    missing = _run(
        "pack",
        "--dist",
        str(tmp_path / "missing"),
        "--sha",
        SHA,
        "--output-dir",
        str(tmp_path / "out"),
    )
    assert missing.returncode != 0
    assert "missing" in missing.stderr

    dist = _make_dist(tmp_path)
    bad_sha = _run(
        "pack",
        "--dist",
        str(dist),
        "--sha",
        "not-a-sha",
        "--output-dir",
        str(tmp_path / "out"),
    )
    assert bad_sha.returncode != 0
    assert "source SHA" in bad_sha.stderr


def test_verify_refuses_checksum_size_manifest_and_sha_tampering(tmp_path):
    output, _, outputs, result = _pack(tmp_path)
    assert result.returncode == 0, result.stderr
    archive = output / "react-artifact.tar.gz"
    original_checksum = outputs["sha256"]

    wrong_checksum = _verify(archive, checksum="0" * 64)
    assert wrong_checksum.returncode != 0
    assert "checksum does not match" in wrong_checksum.stderr

    wrong_size = _verify(archive, checksum=original_checksum, size=1)
    assert wrong_size.returncode != 0
    assert "size" in wrong_size.stderr

    wrong_sha = _verify(archive, sha=OTHER_SHA, checksum=original_checksum)
    assert wrong_sha.returncode != 0
    assert "does not match the requested SHA" in wrong_sha.stderr

    no_manifest = tmp_path / "no-manifest.tar.gz"
    checksum = _write_tar(
        no_manifest,
        [("index.html", "<html></html>", "file"), ("assets", "", "dir")],
    )
    missing_manifest = _verify(no_manifest, checksum=checksum)
    assert missing_manifest.returncode != 0
    assert "missing manifest.json" in missing_manifest.stderr

    no_source = tmp_path / "no-source.tar.gz"
    checksum = _write_tar(
        no_source,
        [
            ("index.html", "<html></html>", "file"),
            ("manifest.json", json.dumps({"build": {"node_version": "v24"}}), "file"),
        ],
    )
    missing_source = _verify(no_source, checksum=checksum)
    assert missing_source.returncode != 0
    assert "no valid source_sha" in missing_source.stderr

    no_build = tmp_path / "no-build.tar.gz"
    checksum = _write_tar(
        no_build,
        [
            ("index.html", "<html></html>", "file"),
            ("manifest.json", json.dumps({"source_sha": SHA}), "file"),
        ],
    )
    missing_build = _verify(no_build, checksum=checksum)
    assert missing_build.returncode != 0
    assert "no build metadata" in missing_build.stderr


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        (
            [
                ("index.html", "<html></html>", "file"),
                ("manifest.json", _manifest(), "file"),
                ("assets/escape", "../outside", "symlink"),
            ],
            "forbidden member type",
        ),
        (
            [
                ("index.html", "<html></html>", "file"),
                ("manifest.json", _manifest(), "file"),
                ("../escape", "bad", "file"),
            ],
            "traversal path",
        ),
        (
            [
                ("index.html", "<html></html>", "file"),
                ("manifest.json", _manifest(), "file"),
                ("/absolute", "bad", "file"),
            ],
            "unsafe path",
        ),
        (
            [
                ("index.html", "<html></html>", "file"),
                ("manifest.json", _manifest(), "file"),
                ("assets/hard", "index.html", "hardlink"),
            ],
            "forbidden member type",
        ),
        (
            [
                ("index.html", "<html></html>", "file"),
                ("manifest.json", _manifest(), "file"),
                ("assets/pipe", "", "fifo"),
            ],
            "forbidden member type",
        ),
    ],
)
def test_verify_refuses_unsafe_archive_members(tmp_path, entries, message):
    archive = tmp_path / "bad.tar.gz"
    checksum = _write_tar(archive, entries)

    result = _verify(archive, checksum=checksum)

    assert result.returncode != 0
    assert message in result.stderr


def test_verify_requires_a_checksum_argument(tmp_path):
    output, _, _, result = _pack(tmp_path)
    assert result.returncode == 0, result.stderr
    missing = _run(
        "verify",
        "--archive",
        str(output / "react-artifact.tar.gz"),
        "--sha",
        SHA,
    )
    assert missing.returncode != 0
    assert "required" in missing.stderr


def _run_stage(
    store: Path,
    archive: Path,
    *,
    sha: str = SHA,
    checksum: str | None = None,
    size: int | None = None,
    data: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    checksum = checksum if checksum is not None else _digest(archive)
    size = size if size is not None else archive.stat().st_size
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "stage",
            "--store",
            str(store),
            "--sha",
            sha,
            "--checksum",
            checksum,
            "--bytes",
            str(size),
        ],
        input=archive.read_bytes() if data is None else data,
        capture_output=True,
        check=False,
        timeout=30,
    )


def test_stage_extracts_the_verified_archive_into_the_staging_tree(tmp_path):
    output, _, _, result = _pack(tmp_path)
    assert result.returncode == 0, result.stderr
    archive = output / "react-artifact.tar.gz"
    store = tmp_path / "store"

    staged = _run_stage(store, archive)

    assert staged.returncode == 0, staged.stderr.decode()
    summary = json.loads(staged.stdout.decode())
    target = store / ".staging" / SHA
    assert summary["staging"] == str(target)
    assert summary["source_sha"] == SHA
    assert (target / "index.html").is_file()
    assert (target / "assets" / "app.js").is_file()
    manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_sha"] == SHA
    assert [path.name for path in (store / ".staging").iterdir()] == [SHA]
    assert not (store / "current").exists()


def test_stage_rejects_mismatches_and_malformed_content_without_staging(tmp_path):
    output, _, outputs, result = _pack(tmp_path)
    assert result.returncode == 0, result.stderr
    archive = output / "react-artifact.tar.gz"
    store = tmp_path / "store"

    bad_data = b"not an archive"
    cases = [
        (_run_stage(store, archive, checksum="0" * 64), "checksum does not match"),
        (_run_stage(store, archive, sha=OTHER_SHA), "does not match the requested SHA"),
        (_run_stage(store, archive, size=archive.stat().st_size - 1), "size"),
        (
            _run_stage(
                store,
                archive,
                checksum=hashlib.sha256(bad_data).hexdigest(),
                data=bad_data,
                size=len(bad_data),
            ),
            "archive is malformed",
        ),
    ]
    malformed = tmp_path / "malformed.tar.gz"
    checksum = _write_tar(
        malformed,
        [
            ("index.html", "<html></html>", "file"),
            ("manifest.json", _manifest(), "file"),
            ("../escape", "bad", "file"),
        ],
    )
    cases.append((_run_stage(store, malformed, checksum=checksum), "traversal path"))
    symlinked = tmp_path / "symlink.tar.gz"
    checksum = _write_tar(
        symlinked,
        [
            ("index.html", "<html></html>", "file"),
            ("manifest.json", _manifest(), "file"),
            ("assets/link", "/etc/passwd", "symlink"),
        ],
    )
    cases.append((_run_stage(store, symlinked, checksum=checksum), "forbidden member type"))

    for staged, message in cases:
        assert staged.returncode != 0
        assert message in staged.stderr.decode()
        assert not (store / ".staging" / SHA).exists()

    oversized = _run_stage(store, archive, checksum=outputs["sha256"], size=33554433)
    assert oversized.returncode != 0
    assert "between 1 and" in oversized.stderr.decode()
    assert not (store / ".staging" / SHA).exists()
