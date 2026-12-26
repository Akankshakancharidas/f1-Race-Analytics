"""Tamper-evidence for downloaded data: SHA-256 manifest.

Every raw file gets a hash recorded in data/manifest.json when it is downloaded.
Before analysis, `verify_manifest` recomputes the hashes and reports any file that
is missing or has changed.

Limits (be honest about these in the README): a manifest detects accidental
corruption and silent edits to the data files. It does not stop someone who edits
BOTH a file and the manifest, so commit the manifest to Git and review its diffs.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    """Calculate SHA-256 after normalising line endings."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def load_manifest(manifest_path: Path) -> dict:
    if not manifest_path.exists():
        return {"version": 1, "files": {}}
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def record_files(manifest_path: Path, root: Path, files: list[Path]) -> None:
    """Add or update entries for `files` (paths are stored relative to `root`)."""
    manifest = load_manifest(manifest_path)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for f in files:
        rel = f.resolve().relative_to(root.resolve()).as_posix()
        manifest["files"][rel] = {
            "sha256": sha256_file(f),
            "bytes": f.stat().st_size,
            "recorded_utc": now,
        }
    manifest["files"] = dict(sorted(manifest["files"].items()))
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def verify_manifest(manifest_path: Path, root: Path, only: list[Path] | None = None) -> list[dict]:
    """Return one dict per checked file: {file, status} with status OK / MISMATCH / MISSING / UNTRACKED."""
    manifest = load_manifest(manifest_path)["files"]
    results = []
    if only is None:
        for rel, meta in manifest.items():
            p = root / rel
            if not p.exists():
                results.append({"file": rel, "status": "MISSING"})
            elif sha256_file(p) != meta["sha256"]:
                results.append({"file": rel, "status": "MISMATCH"})
            else:
                results.append({"file": rel, "status": "OK"})
    else:
        for p in only:
            rel = p.resolve().relative_to(root.resolve()).as_posix()
            if rel not in manifest:
                results.append({"file": rel, "status": "UNTRACKED"})
            elif not p.exists():
                results.append({"file": rel, "status": "MISSING"})
            elif sha256_file(p) != manifest[rel]["sha256"]:
                results.append({"file": rel, "status": "MISMATCH"})
            else:
                results.append({"file": rel, "status": "OK"})
    return results


def make_read_only(path: Path) -> None:
    os.chmod(path, stat.S_IREAD)


def make_writable(path: Path) -> None:
    if path.exists():
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
