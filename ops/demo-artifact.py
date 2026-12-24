#!/usr/bin/env python3
"""Build and verify the sealed demo client artifact.

The artifact is one gzip-compressed tar archive whose root contains the built
`demo/dist` files plus an internal `manifest.json` (source SHA and build
metadata). A `.sha256` sidecar records the archive digest; the digest and byte
size are also emitted as workflow outputs for the restricted delivery request.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
CHECKSUM_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAX_MEMBERS = 5000
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024


def fail(message: str) -> None:
    print(f"demo-artifact: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tarinfo(name: str, size: int, mode: int, kind: bytes) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.size = size
    info.mode = mode
    info.mtime = 0
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.type = kind
    return info


def _collect_dist(dist: Path) -> tuple[list[str], list[tuple[str, Path]]]:
    if not dist.is_dir():
        fail(f"dist directory is missing: {dist}")
    index = dist / "index.html"
    if index.is_symlink() or not index.is_file():
        fail(f"dist is missing a regular index.html: {dist}")
    directories: set[str] = set()
    files: list[tuple[str, Path]] = []
    for root, dirnames, filenames in os.walk(dist, followlinks=False):
        root_path = Path(root)
        for name in list(dirnames):
            path = root_path / name
            if path.is_symlink():
                fail(f"dist contains a symlink directory: {path}")
        for name in filenames:
            path = root_path / name
            mode = path.lstat().st_mode
            if not stat.S_ISREG(mode):
                fail(f"dist contains a non-regular file: {path}")
            relative = path.relative_to(dist).as_posix()
            if relative == "manifest.json":
                fail("dist must not already contain manifest.json")
            files.append((relative, path))
        for name in dirnames:
            path = root_path / name
            relative = path.relative_to(dist).as_posix()
            if relative != ".":
                directories.add(relative)
    if not files:
        fail(f"dist is empty: {dist}")
    if len(files) + len(directories) + 1 > MAX_MEMBERS:
        fail("dist exceeds the artifact file-count limit")
    return sorted(directories), sorted(files)


def pack(args: argparse.Namespace) -> int:
    sha = args.sha
    if not SHA_PATTERN.fullmatch(sha):
        fail("source SHA must be 40 lowercase hexadecimal characters")
    dist = Path(args.dist)
    directories, files = _collect_dist(dist)

    manifest = {
        "schema": 1,
        "source_sha": sha,
        "build": {
            "node_version": args.node_version or "unknown",
            "npm_version": args.npm_version or "unknown",
        },
    }
    manifest_bytes = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / "demo-artifact.tar.gz"
    temporary = output_dir / ".demo-artifact.tar.gz.tmp"
    try:
        with temporary.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
                    tar.addfile(
                        _tarinfo("manifest.json", len(manifest_bytes), 0o644, tarfile.REGTYPE),
                        _bytes_stream(manifest_bytes),
                    )
                    for directory in directories:
                        tar.addfile(
                            _tarinfo(directory, 0, 0o755, tarfile.DIRTYPE)
                        )
                    for relative, path in files:
                        data = path.read_bytes()
                        tar.addfile(
                            _tarinfo(relative, len(data), 0o644, tarfile.REGTYPE),
                            _bytes_stream(data),
                        )
        temporary.replace(archive)
    finally:
        if temporary.exists():
            temporary.unlink()

    digest = sha256_file(archive)
    size = archive.stat().st_size
    sidecar = output_dir / f"{archive.name}.sha256"
    sidecar.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")

    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as output:
            output.write(f"archive={archive}\n")
            output.write(f"sha256={digest}\n")
            output.write(f"bytes={size}\n")
    print(
        json.dumps(
            {
                "archive": str(archive),
                "bytes": size,
                "sha256": digest,
                "source_sha": sha,
            },
            sort_keys=True,
        )
    )
    return 0


class _bytes_stream:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._position = 0

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            chunk = self._data[self._position :]
            self._position = len(self._data)
            return chunk
        chunk = self._data[self._position : self._position + size]
        self._position += len(chunk)
        return chunk


def _normalized_member(name: str) -> str:
    if not name or name.startswith("/") or "\\" in name:
        fail(f"archive contains an unsafe path: {name!r}")
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        fail(f"archive contains a traversal path: {name!r}")
    return "/".join(parts)


def verify(args: argparse.Namespace) -> int:
    archive = Path(args.archive)
    if not archive.is_file():
        fail(f"archive is missing: {archive}")
    if not CHECKSUM_PATTERN.fullmatch(args.checksum):
        fail("checksum must be 64 lowercase hexadecimal characters")
    size = archive.stat().st_size
    if size > MAX_ARCHIVE_BYTES:
        fail(f"archive is too large: {size} bytes")
    if args.bytes is not None:
        if args.bytes < 0 or args.bytes != size:
            fail(f"archive size {size} does not match the requested {args.bytes}")
    digest = sha256_file(archive)
    if digest != args.checksum:
        fail("archive checksum does not match the requested checksum")

    names: set[str] = set()
    manifest_bytes: bytes | None = None
    has_index = False
    expanded = 0
    try:
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            if len(members) > MAX_MEMBERS:
                fail("archive exceeds the member limit")
            for member in members:
                normalized = _normalized_member(member.name)
                if normalized in names:
                    fail(f"archive contains a duplicate member: {normalized}")
                names.add(normalized)
                if not (member.isfile() or member.isdir()):
                    fail(f"archive contains a forbidden member type: {member.name}")
                if member.isdir():
                    continue
                expanded += member.size
                if expanded > MAX_UNCOMPRESSED_BYTES:
                    fail("archive exceeds the uncompressed size limit")
                if normalized == "index.html":
                    if not member.isfile():
                        fail("archive index.html is not a regular file")
                    has_index = True
                if normalized == "manifest.json":
                    if member.size > MAX_MANIFEST_BYTES:
                        fail("archive manifest.json is too large")
                    stream = tar.extractfile(member)
                    if stream is None:
                        fail("archive manifest.json is unreadable")
                    manifest_bytes = stream.read()
    except (tarfile.TarError, OSError, EOFError) as exc:
        fail(f"archive is malformed: {exc}")

    if not has_index:
        fail("archive is missing index.html")
    if manifest_bytes is None:
        fail("archive is missing manifest.json")
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"archive manifest.json is invalid: {exc}")
    if not isinstance(manifest, dict):
        fail("archive manifest.json must be an object")
    source_sha = manifest.get("source_sha")
    if not isinstance(source_sha, str) or not SHA_PATTERN.fullmatch(source_sha):
        fail("archive manifest has no valid source_sha")
    if source_sha != args.sha:
        fail(
            f"archive source_sha {source_sha} does not match the requested SHA {args.sha}"
        )
    build = manifest.get("build")
    if not isinstance(build, dict) or not build:
        fail("archive manifest has no build metadata")
    if not all(
        isinstance(key, str)
        and key
        and isinstance(value, str)
        and value
        for key, value in build.items()
    ):
        fail("archive manifest build metadata is malformed")

    print(
        json.dumps(
            {
                "bytes": size,
                "files": len(names),
                "sha256": digest,
                "source_sha": source_sha,
            },
            sort_keys=True,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    pack_parser = subparsers.add_parser("pack", help="package demo/dist with manifest")
    pack_parser.add_argument("--dist", required=True)
    pack_parser.add_argument("--sha", required=True)
    pack_parser.add_argument("--output-dir", required=True)
    pack_parser.add_argument("--node-version", default="unknown")
    pack_parser.add_argument("--npm-version", default="unknown")
    pack_parser.add_argument("--github-output", default="")
    pack_parser.set_defaults(handler=pack)

    verify_parser = subparsers.add_parser("verify", help="verify artifact provenance")
    verify_parser.add_argument("--archive", required=True)
    verify_parser.add_argument("--sha", required=True)
    verify_parser.add_argument("--checksum", required=True)
    verify_parser.add_argument("--bytes", type=int, default=None)
    verify_parser.set_defaults(handler=verify)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
