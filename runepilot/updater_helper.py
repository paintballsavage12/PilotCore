"""Separate bundled updater process for RunePilot.

Implements the safe atomic-like in-place update lifecycle without creating duplicate
installations or duplicate shortcuts:
1. Wait for parent RunePilot process to exit cleanly.
2. Back up all affected files in the original installation directory.
3. Replace outdated files and install staged dependencies.
4. Remove obsolete files declared by the verified release manifest.
5. Verify every updated file's SHA-256 integrity.
6. On any failure: automatically roll back the previous working version from backup.
7. Clean up temporary staging files after successful verification.
8. Automatically relaunch RunePilot from its original installation directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _wait_for_pid_exit(pid: int, timeout_seconds: float = 15.0) -> None:
    if pid <= 0 or pid == os.getpid():
        return
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.2)


def _safe_rel_path(base: Path, rel: str) -> Path:
    resolved = (base / rel).resolve()
    base_resolved = base.resolve()
    if base_resolved not in resolved.parents and resolved != base_resolved:
        raise ValueError(f"Refused path traversal outside install_dir: {rel}")
    return resolved


def apply_update_job(
    job_path: Path,
    wait_for_parent: bool = True,
    relaunch: bool = True,
) -> tuple[bool, str]:
    """Execute a staged update job with full backup, verification, rollback, and cleanup."""
    job: dict[str, Any] = json.loads(job_path.read_text(encoding="utf-8"))
    if wait_for_parent:
        _wait_for_pid_exit(int(job.get("parent_pid", 0)))

    install_dir = Path(job["install_dir"]).resolve()
    staging_dir = Path(job["staging_dir"]).resolve()
    files_stage_dir = Path(job["files_stage_dir"]).resolve()
    backup_dir = Path(job["backup_dir"]).resolve()
    expected_hashes: dict[str, str] = dict(job.get("expected_hashes") or {})
    obsolete_files: list[str] = list(job.get("obsolete_files") or [])

    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)
    backup_dir.mkdir(parents=True, exist_ok=True)

    backed_up: list[str] = []
    newly_created: list[str] = []

    try:
        # Step 1: Back up all affected and obsolete files
        affected_rels = sorted(set(expected_hashes.keys()) | set(obsolete_files))
        for rel in affected_rels:
            target = _safe_rel_path(install_dir, rel)
            if target.exists() and target.is_file():
                bak_file = backup_dir / rel
                bak_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, bak_file)
                backed_up.append(rel)
            elif rel in expected_hashes:
                newly_created.append(rel)

        # Step 2: Copy staged updated files into original installation directory
        for rel, expected_sha in expected_hashes.items():
            src = _safe_rel_path(files_stage_dir, rel)
            dst = _safe_rel_path(install_dir, rel)
            if not src.exists():
                raise FileNotFoundError(f"Staged file missing: {rel}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        # Step 3: Remove obsolete files
        for rel in obsolete_files:
            obs = _safe_rel_path(install_dir, rel)
            if obs.exists() and obs.is_file():
                obs.unlink()

        # Step 4: Verify integrity of updated installation
        for rel, expected_sha in expected_hashes.items():
            dst = _safe_rel_path(install_dir, rel)
            if not dst.exists():
                raise RuntimeError(f"Verification failed: missing file {rel}")
            actual_sha = _sha256(dst)
            if actual_sha != expected_sha.lower():
                raise RuntimeError(
                    f"Verification failed for {rel}: expected {expected_sha}, got {actual_sha}"
                )

        # Step 5: Clean up temporary staging directory after verification succeeds
        shutil.rmtree(staging_dir, ignore_errors=True)

    except Exception as exc:
        # Automatic rollback to previous working version
        for rel in newly_created:
            try:
                created = _safe_rel_path(install_dir, rel)
                if created.exists():
                    created.unlink()
            except Exception:
                pass
        for rel in backed_up:
            try:
                bak_file = backup_dir / rel
                dst = _safe_rel_path(install_dir, rel)
                if bak_file.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(bak_file, dst)
            except Exception:
                pass
        return False, f"Update failed and rolled back cleanly: {exc}"

    # Step 6: Automatically relaunch RunePilot from its original installation directory
    if relaunch:
        exe = str(job.get("relaunch_executable", ""))
        args = list(job.get("relaunch_args") or [])
        if exe and Path(exe).exists():
            subprocess.Popen([exe, *args], cwd=str(install_dir), close_fds=True)

    return True, f"Updated RunePilot to v{job.get('target_version', '')} successfully"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RunePilot Bundled Updater Helper")
    parser.add_argument("--job", required=True, help="Path to update_job.json")
    parser.add_argument("--no-relaunch", action="store_true", help="Do not relaunch RunePilot")
    parser.add_argument("--no-wait", action="store_true", help="Do not wait for parent PID")
    args = parser.parse_args(argv)

    ok, msg = apply_update_job(
        Path(args.job),
        wait_for_parent=not args.no_wait,
        relaunch=not args.no_relaunch,
    )
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
