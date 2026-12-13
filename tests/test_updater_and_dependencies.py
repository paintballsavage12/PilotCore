"""Tests for DependencyManager, incremental UpdateManager, and updater_helper rollback."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from runepilot.core.dependency_manager import DependencyManager
from runepilot.core.update_manager import UpdateManager, VersionManifest
from runepilot.updater_helper import apply_update_job


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def test_dependency_manager_verifies_runtime_and_sha256(tmp_path: Path) -> None:
    dm = DependencyManager()
    assert dm.all_required_present() is True

    sample = tmp_path / "payload.bin"
    sample.write_bytes(b"runepilot-integrity-check")
    digest = dm.compute_sha256(sample)
    assert dm.verify_sha256(sample, digest) is True
    assert dm.verify_sha256(sample, "0" * 64) is False


def test_manifest_authenticity_and_incremental_diff(app_paths, activity_logger, tmp_path: Path) -> None:
    dm = DependencyManager()
    install_dir = tmp_path / "install"
    install_dir.mkdir()

    # Existing files in install_dir: one unchanged, one outdated, one obsolete
    (install_dir / "same.dll").write_bytes(b"unchanged")
    (install_dir / "app.bin").write_bytes(b"old-version")
    (install_dir / "legacy.bin").write_bytes(b"remove-me")

    manifest_dict = {
        "version": "1.2.0",
        "channel": "stable",
        "release_date": "2026-12-13",
        "release_notes": "Added improvements.",
        "minimum_compatible_version": "1.0.0",
        "files": {
            "same.dll": {
                "url": "https://example.com/same.dll",
                "version": "1.0.0",
                "sha256": _sha(b"unchanged"),
                "size": 9,
            },
            "app.bin": {
                "url": "https://example.com/app.bin",
                "version": "1.2.0",
                "sha256": _sha(b"new-version"),
                "size": 11,
            },
        },
        "changed_files": ["app.bin"],
        "obsolete_files": ["legacy.bin"],
        "required_dependencies": [],
        "full_package": {
            "filename": "RunePilot-full.zip",
            "url": "https://example.com/RunePilot-full.zip",
            "sha256": _sha(b"zip"),
        },
    }
    manifest = VersionManifest.from_dict(manifest_dict)
    manifest_dict["manifest_digest"] = manifest.compute_digest()
    verified_manifest = VersionManifest.from_dict(manifest_dict)
    assert verified_manifest.verify_authenticity() is True

    updater = UpdateManager(app_paths, activity_logger, dm, "runepilot/runepilot")
    plan = updater.compute_update_plan(verified_manifest, install_dir=install_dir)
    assert plan.mode == "incremental"
    assert [f.relative_path for f in plan.files_to_download] == ["app.bin"]
    assert plan.obsolete_files_to_remove == ["legacy.bin"]

    # Tampered manifest must fail authenticity check
    tampered = dict(manifest_dict)
    tampered["manifest_digest"] = "f" * 64
    with pytest.raises(ValueError, match="authenticity"):
        updater.compute_update_plan(VersionManifest.from_dict(tampered), install_dir=install_dir)

    # Below minimum_compatible_version triggers full_package fallback
    incompatible = dict(manifest_dict)
    incompatible["minimum_compatible_version"] = "2.0.0"
    m_incompat = VersionManifest.from_dict(incompatible)
    incompatible["manifest_digest"] = m_incompat.compute_digest()
    plan_full = updater.compute_update_plan(
        VersionManifest.from_dict(incompatible), install_dir=install_dir
    )
    assert plan_full.mode == "full_package"


def test_updater_blocks_while_training_active(app_paths, activity_logger) -> None:
    dm = DependencyManager()
    updater = UpdateManager(
        app_paths,
        activity_logger,
        dm,
        "runepilot/runepilot",
        is_training_active_cb=lambda: True,
    )
    rel = updater.parse_release_payload({"tag_name": "v2.0.0", "body": "New", "assets": []})
    with pytest.raises(RuntimeError, match="training routine is active"):
        updater.stage_update(rel)


def test_updater_helper_applies_update_and_rolls_back_on_failure(tmp_path: Path) -> None:
    install_dir = tmp_path / "app"
    staging_dir = tmp_path / "staging"
    files_stage = staging_dir / "files"
    backup_dir = tmp_path / "backup"
    install_dir.mkdir()
    files_stage.mkdir(parents=True)

    (install_dir / "core.bin").write_bytes(b"v1-data")
    (install_dir / "obsolete.bin").write_bytes(b"old-obsolete")
    (files_stage / "core.bin").write_bytes(b"v2-data")

    job_path = staging_dir / "update_job.json"
    job_path.write_text(
        json.dumps(
            {
                "mode": "incremental",
                "parent_pid": 0,
                "current_version": "1.0.0",
                "target_version": "1.1.0",
                "install_dir": str(install_dir),
                "staging_dir": str(staging_dir),
                "files_stage_dir": str(files_stage),
                "backup_dir": str(backup_dir),
                "expected_hashes": {"core.bin": _sha(b"v2-data")},
                "obsolete_files": ["obsolete.bin"],
            }
        ),
        encoding="utf-8",
    )

    ok, _msg = apply_update_job(job_path, wait_for_parent=False, relaunch=False)
    assert ok is True
    assert (install_dir / "core.bin").read_bytes() == b"v2-data"
    assert not (install_dir / "obsolete.bin").exists()
    assert not staging_dir.exists()

    # Now simulate a corrupted hash -> must automatically roll back to v2-data
    staging_bad = tmp_path / "staging_bad"
    files_bad = staging_bad / "files"
    files_bad.mkdir(parents=True)
    (files_bad / "core.bin").write_bytes(b"corrupted-v3")
    bad_job = staging_bad / "update_job.json"
    bad_job.write_text(
        json.dumps(
            {
                "mode": "incremental",
                "parent_pid": 0,
                "current_version": "1.1.0",
                "target_version": "1.2.0",
                "install_dir": str(install_dir),
                "staging_dir": str(staging_bad),
                "files_stage_dir": str(files_bad),
                "backup_dir": str(backup_dir),
                "expected_hashes": {"core.bin": _sha(b"expected-different-bytes")},
                "obsolete_files": [],
            }
        ),
        encoding="utf-8",
    )
    ok_bad, msg_bad = apply_update_job(bad_job, wait_for_parent=False, relaunch=False)
    assert ok_bad is False
    assert "rolled back" in msg_bad.lower()
    assert (install_dir / "core.bin").read_bytes() == b"v2-data"
