"""Separate bundled updater process for RunePilot / Pilot Core.

Implements a Windows-safe in-place update lifecycle without creating duplicate
installations or duplicate shortcuts:
1. Wait reliably for the parent RunePilot process to exit cleanly.
2. Skip files whose SHA-256 already matches the target release (fast & avoids touching locked DLLs).
3. Back up all modified/obsolete files in the original installation directory.
4. Replace changed files using Windows-safe rename-aside (*.old) if a file is locked by the updater itself.
5. Remove obsolete files declared by the verified release manifest.
6. Verify every updated file's SHA-256 integrity.
7. On any failure: automatically roll back the previous working version from backup.
8. Clean up temporary staging files and automatically relaunch Pilot Core / RunePilot.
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


def _wait_for_pid_exit(pid: int, timeout_seconds: float = 20.0) -> None:
    if pid <= 0 or pid == os.getpid():
        return
    if sys.platform == "win32":
        try:
            import ctypes

            SYNCHRONIZE = 0x00100000
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
            if handle:
                try:
                    kernel32.WaitForSingleObject(handle, int(timeout_seconds * 1000))
                finally:
                    kernel32.CloseHandle(handle)
                time.sleep(0.4)
                return
        except Exception:
            pass

    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            time.sleep(0.3)
            return
        time.sleep(0.2)


def _safe_rel_path(base: Path, rel: str) -> Path:
    resolved = (base / rel).resolve()
    base_resolved = base.resolve()
    if base_resolved not in resolved.parents and resolved != base_resolved:
        raise ValueError(f"Refused path traversal outside install_dir: {rel}")
    return resolved


def _copy_replacing_locked(src: Path, dst: Path) -> None:
    """Copy src -> dst, renaming a locked Windows executable/DLL aside as .old if needed."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            shutil.copy2(src, dst)
            return
        except PermissionError:
            if sys.platform == "win32" and dst.exists():
                old_path = dst.with_name(dst.name + ".old")
                try:
                    if old_path.exists():
                        old_path.unlink(missing_ok=True)
                except OSError:
                    old_path = dst.with_name(f"{dst.name}.{int(time.time())}.old")
                try:
                    os.replace(dst, old_path)
                    shutil.copy2(src, dst)
                    return
                except OSError:
                    pass
            if attempt < 3:
                time.sleep(0.5)
            else:
                raise


def _write_updater_log(staging_dir: Path, message: str) -> None:
    try:
        log_dir = staging_dir.parent.parent / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "updater.log").open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
    except Exception:
        pass


def _cleanup_old_files(install_dir: Path) -> None:
    try:
        for old in install_dir.rglob("*.old"):
            if old.is_file():
                try:
                    old.unlink(missing_ok=True)
                except OSError:
                    pass
    except Exception:
        pass


def apply_update_job(
    job_path: Path,
    wait_for_parent: bool = True,
    relaunch: bool = True,
) -> tuple[bool, str]:
    """Execute a staged update job with full backup, verification, rollback, and relaunch."""
    job: dict[str, Any] = json.loads(job_path.read_text(encoding="utf-8"))
    install_dir = Path(job["install_dir"]).resolve()
    staging_dir = Path(job["staging_dir"]).resolve()
    files_stage_dir = Path(job["files_stage_dir"]).resolve()
    backup_dir = Path(job["backup_dir"]).resolve()
    expected_hashes: dict[str, str] = dict(job.get("expected_hashes") or {})
    obsolete_files: list[str] = list(job.get("obsolete_files") or [])

    _write_updater_log(staging_dir, f"Starting update to v{job.get('target_version', '')}")

    if wait_for_parent:
        _wait_for_pid_exit(int(job.get("parent_pid", 0)))

    _cleanup_old_files(install_dir)

    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)
    backup_dir.mkdir(parents=True, exist_ok=True)

    backed_up: list[str] = []
    newly_created: list[str] = []
    changed_rels: dict[str, str] = {}

    try:
        # Step 1: Identify files that actually changed (skip identical files to avoid locked DLLs)
        for rel, expected_sha in expected_hashes.items():
            dst = _safe_rel_path(install_dir, rel)
            if dst.exists() and dst.is_file():
                try:
                    if _sha256(dst) == expected_sha.lower():
                        continue
                except OSError:
                    pass
            changed_rels[rel] = expected_sha

        # Step 2: Back up all modified and obsolete files
        affected_rels = sorted(set(changed_rels.keys()) | set(obsolete_files))
        for rel in affected_rels:
            target = _safe_rel_path(install_dir, rel)
            if target.exists() and target.is_file():
                bak_file = backup_dir / rel
                bak_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, bak_file)
                backed_up.append(rel)
            elif rel in changed_rels:
                newly_created.append(rel)

        # Step 3: Copy changed staged files into original installation directory
        for rel in changed_rels:
            src = _safe_rel_path(files_stage_dir, rel)
            dst = _safe_rel_path(install_dir, rel)
            if not src.exists():
                raise FileNotFoundError(f"Staged file missing: {rel}")
            _copy_replacing_locked(src, dst)

        # Step 4: Remove obsolete files
        for rel in obsolete_files:
            obs = _safe_rel_path(install_dir, rel)
            if obs.exists() and obs.is_file():
                obs.unlink()

        # Step 5: Verify integrity of all changed files
        for rel, expected_sha in changed_rels.items():
            dst = _safe_rel_path(install_dir, rel)
            if not dst.exists():
                raise RuntimeError(f"Verification failed: missing file {rel}")
            actual_sha = _sha256(dst)
            if actual_sha != expected_sha.lower():
                raise RuntimeError(
                    f"Verification failed for {rel}: expected {expected_sha}, got {actual_sha}"
                )

        # Step 6: Clean up temporary staging directory after verification succeeds
        shutil.rmtree(staging_dir, ignore_errors=True)
        _write_updater_log(
            staging_dir,
            f"Verified and applied {len(changed_rels)} changed file(s) successfully.",
        )

    except Exception as exc:
        _write_updater_log(staging_dir, f"Update failed, rolling back: {exc}")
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
                    _copy_replacing_locked(bak_file, dst)
            except Exception:
                pass
        return False, f"Update failed and rolled back cleanly: {exc}"

    # Step 7: Automatically relaunch Pilot Core / RunePilot from its original installation directory
    if relaunch:
        exe = str(job.get("relaunch_executable", ""))
        args = list(job.get("relaunch_args") or [])
        if exe and Path(exe).exists():
            kwargs: dict[str, Any] = {"cwd": str(install_dir), "close_fds": True}
            if sys.platform == "win32":
                kwargs["creationflags"] = (
                    getattr(subprocess, "DETACHED_PROCESS", 0)
                    | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                )
            subprocess.Popen([exe, *args], **kwargs)
            _write_updater_log(staging_dir, f"Relaunched {exe}")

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
