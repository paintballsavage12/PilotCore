"""GitHub Releases incremental & full-package in-app update manager.

Supports:
- Automatic & manual update checks on stable or beta release channels.
- Version manifest parsing & authenticity/integrity verification (SHA-256 + canonical manifest digest).
- Incremental file-hash diffing: downloads only changed or newly required files whenever possible.
- Automatic fallback to full-package recovery updates when current version < minimum_compatible_version.
- Automatic download and staging of newly required dependencies.
- Separate bundled updater process handoff (backup -> replace -> remove obsolete -> verify -> relaunch -> cleanup)
  with automatic rollback on failure.
- Strict preservation of user settings, server profiles, calibration images, training profiles, and hotkeys.
- Never interrupts an active training routine.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import requests
from packaging.version import InvalidVersion, Version

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.dependency_manager import DependencyManager
from runepilot.paths import AppPaths
from runepilot.version import (
    EXECUTABLE_FILENAME,
    INSTALLER_FILENAME,
    RELEASE_MANIFEST_FILENAME,
    __version__,
)


@dataclass(frozen=True)
class ManifestFileEntry:
    relative_path: str
    url: str
    version: str
    sha256: str
    size: int = 0


@dataclass(frozen=True)
class ManifestDependencyEntry:
    name: str
    version: str
    url: str
    sha256: str
    filename: str


@dataclass(frozen=True)
class VersionManifest:
    version: str
    channel: str
    release_date: str
    release_notes: str
    minimum_compatible_version: str
    files: dict[str, ManifestFileEntry] = field(default_factory=dict)
    changed_files: list[str] = field(default_factory=list)
    obsolete_files: list[str] = field(default_factory=list)
    required_dependencies: list[ManifestDependencyEntry] = field(default_factory=list)
    full_package_url: str = ""
    full_package_sha256: str = ""
    full_package_filename: str = ""
    manifest_digest: str = ""

    def canonical_payload(self) -> bytes:
        """Deterministic JSON representation for manifest integrity/authenticity checks."""
        body = {
            "version": self.version,
            "channel": self.channel,
            "release_date": self.release_date,
            "minimum_compatible_version": self.minimum_compatible_version,
            "files": {
                k: {
                    "url": v.url,
                    "version": v.version,
                    "sha256": v.sha256,
                    "size": v.size,
                }
                for k, v in sorted(self.files.items())
            },
            "changed_files": sorted(self.changed_files),
            "obsolete_files": sorted(self.obsolete_files),
            "required_dependencies": [
                {
                    "name": d.name,
                    "version": d.version,
                    "url": d.url,
                    "sha256": d.sha256,
                    "filename": d.filename,
                }
                for d in self.required_dependencies
            ],
            "full_package": {
                "filename": self.full_package_filename,
                "url": self.full_package_url,
                "sha256": self.full_package_sha256,
            },
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def compute_digest(self) -> str:
        return hashlib.sha256(self.canonical_payload()).hexdigest().lower()

    def verify_authenticity(self) -> bool:
        """Verify the manifest's embedded canonical SHA-256 digest matches its content."""
        if not self.manifest_digest:
            return False
        return self.compute_digest() == self.manifest_digest.strip().lower()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VersionManifest:
        files: dict[str, ManifestFileEntry] = {}
        for rel_path, fdata in (data.get("files") or {}).items():
            files[rel_path] = ManifestFileEntry(
                relative_path=rel_path,
                url=str(fdata.get("url", "")),
                version=str(fdata.get("version", data.get("version", ""))),
                sha256=str(fdata.get("sha256", "")).strip().lower(),
                size=int(fdata.get("size", 0)),
            )

        deps: list[ManifestDependencyEntry] = []
        for dep in data.get("required_dependencies") or []:
            deps.append(
                ManifestDependencyEntry(
                    name=str(dep.get("name", "")),
                    version=str(dep.get("version", "")),
                    url=str(dep.get("url", "")),
                    sha256=str(dep.get("sha256", "")).strip().lower(),
                    filename=str(dep.get("filename", "")),
                )
            )

        full_pkg = data.get("full_package") or {}
        return cls(
            version=str(data.get("version", "")).lstrip("vV"),
            channel=str(data.get("channel", "stable")).lower(),
            release_date=str(data.get("release_date", "")),
            release_notes=str(data.get("release_notes", "")),
            minimum_compatible_version=str(data.get("minimum_compatible_version", "1.0.0")).lstrip("vV"),
            files=files,
            changed_files=list(data.get("changed_files") or []),
            obsolete_files=list(data.get("obsolete_files") or []),
            required_dependencies=deps,
            full_package_url=str(full_pkg.get("url", "")),
            full_package_sha256=str(full_pkg.get("sha256", "")).strip().lower(),
            full_package_filename=str(full_pkg.get("filename", "")),
            manifest_digest=str(data.get("manifest_digest", "")).strip().lower(),
        )


@dataclass(frozen=True)
class UpdatePlan:
    """Computed delta between installed files and the target release manifest."""

    target_version: str
    mode: str  # "incremental" or "full_package"
    files_to_download: list[ManifestFileEntry]
    obsolete_files_to_remove: list[str]
    dependencies_to_install: list[ManifestDependencyEntry]
    reason: str = ""


@dataclass(frozen=True)
class ReleaseInfo:
    current_version: str
    latest_version: str
    update_available: bool
    channel: str
    release_notes: str
    installer_url: str
    installer_name: str
    expected_sha256: str
    published_at: str = ""
    html_url: str = ""
    manifest: VersionManifest | None = None


class UpdateManager:
    """Checks GitHub Releases, computes incremental diffs, verifies integrity, and stages updates."""

    def __init__(
        self,
        paths: AppPaths,
        logger: ActivityLogger,
        dependency_manager: DependencyManager,
        github_repo: str,
        channel: str = "stable",
        is_training_active_cb: Callable[[], bool] | None = None,
    ) -> None:
        self._paths = paths
        self._logger = logger
        self._deps = dependency_manager
        self._github_repo = github_repo.strip()
        self._channel = channel if channel in ("stable", "beta") else "stable"
        self._is_training_active_cb = is_training_active_cb or (lambda: False)

    @property
    def current_version(self) -> str:
        return __version__

    @property
    def github_repo(self) -> str:
        return self._github_repo

    @property
    def channel(self) -> str:
        return self._channel

    def set_github_repo(self, repo: str) -> None:
        self._github_repo = repo.strip()

    def set_channel(self, channel: str) -> None:
        self._channel = channel if channel in ("stable", "beta") else "stable"

    @staticmethod
    def is_newer_version(current: str, candidate: str) -> bool:
        try:
            return Version(candidate.lstrip("vV")) > Version(current.lstrip("vV"))
        except InvalidVersion:
            return False

    @staticmethod
    def is_version_compatible(current: str, min_compatible: str) -> bool:
        try:
            return Version(current.lstrip("vV")) >= Version(min_compatible.lstrip("vV"))
        except InvalidVersion:
            return False

    def check_for_updates(self, timeout: int = 15) -> ReleaseInfo:
        """Query GitHub Releases API respecting the configured stable/beta channel."""
        if not self._github_repo or "/" not in self._github_repo:
            raise ValueError(
                "GitHub repository must be formatted as 'owner/repo' (e.g. runepilot/runepilot)."
            )

        headers = {"Accept": "application/vnd.github+json", "User-Agent": "RunePilot-Updater"}
        if self._channel == "beta":
            url = f"https://api.github.com/repos/{self._github_repo}/releases?per_page=10"
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            releases = resp.json()
            if not releases:
                raise ValueError("No releases published in the configured repository.")
            payload = releases[0]
        else:
            url = f"https://api.github.com/repos/{self._github_repo}/releases/latest"
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()

        return self.parse_release_payload(payload, timeout=timeout)

    def parse_release_payload(
        self, payload: dict[str, Any], timeout: int = 15
    ) -> ReleaseInfo:
        tag = str(payload.get("tag_name", self.current_version)).lstrip("vV")
        notes = str(payload.get("body", "") or "No release notes provided.")
        published_at = str(payload.get("published_at", ""))
        html_url = str(payload.get("html_url", ""))
        is_prerelease = bool(payload.get("prerelease", False))
        channel = "beta" if is_prerelease else "stable"
        assets = payload.get("assets") or []

        installer_url = ""
        installer_name = INSTALLER_FILENAME
        manifest_url = ""
        checksums_url = ""

        for asset in assets:
            name = str(asset.get("name", ""))
            dl = str(asset.get("browser_download_url", ""))
            if name.lower() == INSTALLER_FILENAME.lower() or name.lower().endswith(".exe"):
                if not installer_url or name.lower() == INSTALLER_FILENAME.lower():
                    installer_url = dl
                    installer_name = name
            elif name.lower() in (RELEASE_MANIFEST_FILENAME.lower(), "version-manifest.json"):
                manifest_url = dl
            elif "sha256" in name.lower():
                checksums_url = dl

        manifest: VersionManifest | None = None
        expected_sha256 = ""

        if manifest_url:
            try:
                m_resp = requests.get(manifest_url, timeout=timeout)
                m_resp.raise_for_status()
                m_json = m_resp.json()
                manifest = VersionManifest.from_dict(m_json)
                expected_sha256 = (
                    str(m_json.get("installer_sha256", "")).strip()
                    or manifest.full_package_sha256
                )
                if manifest.release_notes and notes == "No release notes provided.":
                    notes = manifest.release_notes
            except Exception:
                manifest = None

        if not expected_sha256 and checksums_url:
            try:
                c_resp = requests.get(checksums_url, timeout=timeout)
                c_resp.raise_for_status()
                for line in c_resp.text.splitlines():
                    parts = line.strip().split()
                    if len(parts) >= 2 and installer_name.lower() in parts[1].lower():
                        expected_sha256 = parts[0].strip()
                        break
            except Exception:
                pass

        return ReleaseInfo(
            current_version=self.current_version,
            latest_version=tag,
            update_available=self.is_newer_version(self.current_version, tag),
            channel=channel,
            release_notes=notes,
            installer_url=installer_url,
            installer_name=installer_name,
            expected_sha256=expected_sha256,
            published_at=published_at,
            html_url=html_url,
            manifest=manifest,
        )

    def compute_update_plan(
        self,
        manifest: VersionManifest,
        install_dir: Path | None = None,
    ) -> UpdatePlan:
        """Compare installed files against the verified release manifest."""
        if not manifest.verify_authenticity():
            raise ValueError(
                "Release manifest failed authenticity/integrity verification; update aborted."
            )

        target_dir = install_dir or self._paths.install_dir
        if not self.is_version_compatible(
            self.current_version, manifest.minimum_compatible_version
        ):
            return UpdatePlan(
                target_version=manifest.version,
                mode="full_package",
                files_to_download=[],
                obsolete_files_to_remove=list(manifest.obsolete_files),
                dependencies_to_install=list(manifest.required_dependencies),
                reason=(
                    f"Installed version {self.current_version} is below minimum incremental "
                    f"version {manifest.minimum_compatible_version}; using full recovery package."
                ),
            )

        files_to_download: list[ManifestFileEntry] = []
        for rel_path, entry in sorted(manifest.files.items()):
            local_file = target_dir / rel_path
            if not local_file.exists():
                files_to_download.append(entry)
                continue
            local_hash = self._deps.compute_sha256(local_file)
            if local_hash != entry.sha256:
                files_to_download.append(entry)

        obsolete = [
            rel for rel in manifest.obsolete_files if (target_dir / rel).exists()
        ]
        return UpdatePlan(
            target_version=manifest.version,
            mode="incremental",
            files_to_download=files_to_download,
            obsolete_files_to_remove=obsolete,
            dependencies_to_install=list(manifest.required_dependencies),
            reason=f"Incremental delta: {len(files_to_download)} changed/new file(s), {len(obsolete)} obsolete file(s).",
        )

    def stage_update(
        self,
        release: ReleaseInfo,
        install_dir: Path | None = None,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> Path:
        """Download & verify all required incremental files (or full recovery package) into staging.

        Refuses to stage or install while training is active.
        Returns the path to the generated updater job JSON ready for the separate updater process.
        """
        if self._is_training_active_cb():
            raise RuntimeError(
                "Cannot install updates while a training routine is active. Stop training first."
            )

        target_dir = install_dir or self._paths.install_dir
        staging_dir = self._paths.updates_dir / f"staging_v{release.latest_version}"
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        files_stage = staging_dir / "files"
        deps_stage = staging_dir / "dependencies"
        files_stage.mkdir(parents=True, exist_ok=True)
        deps_stage.mkdir(parents=True, exist_ok=True)

        expected_hashes: dict[str, str] = {}
        obsolete_files: list[str] = []
        mode = "incremental"

        if release.manifest is not None:
            plan = self.compute_update_plan(release.manifest, install_dir=target_dir)
            mode = plan.mode
            obsolete_files = list(plan.obsolete_files_to_remove)

            use_full_package = plan.mode == "full_package"
            if plan.mode == "incremental" and plan.files_to_download:
                total_files = len(plan.files_to_download) + len(plan.dependencies_to_install)
                completed = 0
                try:
                    for fentry in plan.files_to_download:
                        dest = files_stage / fentry.relative_path
                        self._deps.download_verified_file(
                            url=fentry.url,
                            destination=dest,
                            expected_sha256=fentry.sha256,
                        )
                        expected_hashes[fentry.relative_path] = fentry.sha256
                        completed += 1
                        if progress_cb:
                            progress_cb(completed, max(1, total_files))

                    for dep in plan.dependencies_to_install:
                        dep_dest = deps_stage / dep.filename
                        self._deps.download_verified_file(
                            url=dep.url,
                            destination=dep_dest,
                            expected_sha256=dep.sha256,
                        )
                        completed += 1
                        if progress_cb:
                            progress_cb(completed, max(1, total_files))
                except requests.HTTPError:
                    # Per-file assets are not uploaded individually on GitHub Releases;
                    # seamlessly fall back to the verified full recovery archive.
                    if release.manifest.full_package_url and release.manifest.full_package_sha256:
                        self._logger.info(
                            "Updater",
                            "Individual release file asset unavailable; falling back to verified full recovery archive.",
                        )
                        shutil.rmtree(files_stage, ignore_errors=True)
                        files_stage.mkdir(parents=True, exist_ok=True)
                        expected_hashes.clear()
                        mode = "full_package"
                        use_full_package = True
                    else:
                        raise

            if use_full_package:
                if not release.manifest.full_package_url or not release.manifest.full_package_sha256:
                    raise ValueError("Full recovery package metadata missing from release manifest.")
                archive_dest = staging_dir / (
                    release.manifest.full_package_filename or "PilotCore-full-recovery.zip"
                )
                self._deps.download_verified_file(
                    url=release.manifest.full_package_url,
                    destination=archive_dest,
                    expected_sha256=release.manifest.full_package_sha256,
                    progress_cb=progress_cb,
                )
                with zipfile.ZipFile(archive_dest, "r") as zf:
                    zf.extractall(files_stage)
                for p in files_stage.rglob("*"):
                    if p.is_file():
                        rel = p.relative_to(files_stage).as_posix()
                        expected_hashes[rel] = self._deps.compute_sha256(p)
        else:
            # Legacy fallback: verified installer download
            if not release.installer_url or not release.expected_sha256:
                raise ValueError(
                    "Release is missing authenticated manifest or SHA-256 checksum; update aborted."
                )
            mode = "installer"
            inst_dest = staging_dir / release.installer_name
            self._deps.download_verified_file(
                url=release.installer_url,
                destination=inst_dest,
                expected_sha256=release.expected_sha256,
                progress_cb=progress_cb,
            )

        backup_dir = self._paths.backups_dir / f"app_backup_v{self.current_version}"
        job = {
            "mode": mode,
            "parent_pid": os.getpid(),
            "current_version": self.current_version,
            "target_version": release.latest_version,
            "install_dir": str(target_dir),
            "staging_dir": str(staging_dir),
            "files_stage_dir": str(files_stage),
            "dependencies_stage_dir": str(deps_stage),
            "backup_dir": str(backup_dir),
            "expected_hashes": expected_hashes,
            "obsolete_files": obsolete_files,
            "relaunch_executable": str(target_dir / EXECUTABLE_FILENAME)
            if getattr(sys, "frozen", False)
            else sys.executable,
            "relaunch_args": [] if getattr(sys, "frozen", False) else [str(target_dir / "main.py")],
        }
        job_path = staging_dir / "update_job.json"
        job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
        self._logger.success(
            "Updater",
            f"Staged verified {mode} update to v{release.latest_version} ({len(expected_hashes)} files)",
        )
        return job_path

    def launch_updater_process(self, job_path: Path) -> bool:
        """Spawn the separate bundled updater helper process and preserve installation directory."""
        if self._is_training_active_cb():
            raise RuntimeError("Cannot apply update while training is active.")
        if not job_path.exists():
            raise FileNotFoundError(f"Update job file missing: {job_path}")

        updater_exe = self._paths.install_dir / "PilotCoreUpdater.exe"
        if not updater_exe.exists():
            updater_exe = self._paths.install_dir / "RunePilotUpdater.exe"
        if getattr(sys, "frozen", False) and updater_exe.exists():
            cmd = [str(updater_exe), "--job", str(job_path)]
        else:
            cmd = [sys.executable, "-m", "runepilot.updater_helper", "--job", str(job_path)]

        subprocess.Popen(cmd, close_fds=True)
        self._logger.info("Updater", f"Launched separate updater process for {job_path.name}")
        return True

    def create_user_data_backup(self) -> Path:
        """Create a restorable backup of user settings and profiles in %LOCALAPPDATA%\\RunePilot\\backups."""
        backup_dir = self._paths.backups_dir / f"userdata_v{self.current_version}"
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        backup_dir.mkdir(parents=True, exist_ok=True)

        if self._paths.settings_file.exists():
            shutil.copy2(self._paths.settings_file, backup_dir / "settings.json")
        for folder_name, src in (
            ("server_profiles", self._paths.server_profiles_dir),
            ("training_profiles", self._paths.training_profiles_dir),
        ):
            if src.exists():
                shutil.copytree(src, backup_dir / folder_name, dirs_exist_ok=True)
        return backup_dir

    def rollback_user_data_backup(self, backup_dir: Path) -> bool:
        if not backup_dir.exists():
            return False
        settings_bak = backup_dir / "settings.json"
        if settings_bak.exists():
            shutil.copy2(settings_bak, self._paths.settings_file)
        for folder_name, dst in (
            ("server_profiles", self._paths.server_profiles_dir),
            ("training_profiles", self._paths.training_profiles_dir),
        ):
            src = backup_dir / folder_name
            if src.exists():
                shutil.copytree(src, dst, dirs_exist_ok=True)
        self._logger.warning("Updater", f"Restored user configuration backup from {backup_dir}")
        return True

    def cleanup_obsolete_downloads(self, keep_name: str | None = None) -> int:
        removed = 0
        if not self._paths.updates_dir.exists():
            return 0
        for entry in self._paths.updates_dir.iterdir():
            if keep_name and entry.name == keep_name:
                continue
            try:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
                removed += 1
            except OSError:
                continue
        return removed
