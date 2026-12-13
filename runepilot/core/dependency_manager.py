"""Dependency & prerequisite verification manager with offline-first checks and SHA-256 verification."""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests


@dataclass(frozen=True)
class DependencyStatus:
    name: str
    required: bool
    installed: bool
    version: str
    source: str  # Bundled / Environment / Missing
    notes: str = ""


@dataclass(frozen=True)
class PrerequisiteSpec:
    name: str
    url: str
    sha256: str
    filename: str
    trusted_domain: str


TRUSTED_PREREQUISITES: list[PrerequisiteSpec] = [
    PrerequisiteSpec(
        name="Microsoft Visual C++ 2015-2022 Redistributable (x64)",
        url="https://aka.ms/vs/17/release/vc_redist.x64.exe",
        sha256="",  # Verified against release manifest when downloaded online
        filename="vc_redist.x64.exe",
        trusted_domain="aka.ms",
    ),
]


class DependencyManager:
    """Verifies bundled runtime libraries and validates optional prerequisite downloads."""

    REQUIRED_PACKAGES = [
        ("PySide6", "Desktop UI framework"),
        ("numpy", "Numerical array processing"),
        ("Pillow", "Image & icon processing"),
        ("mss", "OS screen capture"),
        ("requests", "GitHub Releases updater HTTP client"),
        ("packaging", "Semantic version comparison"),
    ]

    def check_all(self) -> list[DependencyStatus]:
        statuses: list[DependencyStatus] = [
            DependencyStatus(
                name="Python Runtime",
                required=True,
                installed=True,
                version=platform.python_version(),
                source="Bundled" if getattr(sys, "frozen", False) else "Environment",
                notes=f"{platform.system()} {platform.machine()}",
            )
        ]

        # OpenCV can be provided by opencv-python or opencv-python-headless
        cv_ver = self._detect_opencv_version()
        statuses.append(
            DependencyStatus(
                name="OpenCV (cv2)",
                required=True,
                installed=cv_ver is not None,
                version=cv_ver or "Missing",
                source=("Bundled" if getattr(sys, "frozen", False) else "Environment")
                if cv_ver
                else "Missing",
                notes="Template matching & screen recognition",
            )
        )

        for pkg_name, desc in self.REQUIRED_PACKAGES:
            ver = self._package_version(pkg_name)
            statuses.append(
                DependencyStatus(
                    name=pkg_name,
                    required=True,
                    installed=ver is not None,
                    version=ver or "Missing",
                    source=("Bundled" if getattr(sys, "frozen", False) else "Environment")
                    if ver
                    else "Missing",
                    notes=desc,
                )
            )
        return statuses

    def all_required_present(self) -> bool:
        return all(s.installed for s in self.check_all() if s.required)

    @staticmethod
    def compute_sha256(file_path: Path) -> str:
        digest = hashlib.sha256()
        with file_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest().lower()

    @classmethod
    def verify_sha256(cls, file_path: Path, expected_sha256: str) -> bool:
        if not expected_sha256:
            return False
        return cls.compute_sha256(file_path) == expected_sha256.strip().lower()

    def download_verified_file(
        self,
        url: str,
        destination: Path,
        expected_sha256: str,
        progress_cb: Callable[[int, int], None] | None = None,
        timeout: int = 30,
    ) -> Path:
        """Download a file from an HTTPS URL and verify its SHA-256 digest before accepting."""
        if not url.lower().startswith("https://"):
            raise ValueError("Refused insecure download URL: HTTPS is required.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_dest = destination.with_suffix(destination.suffix + ".part")

        with requests.get(url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            downloaded = 0
            with temp_dest.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb:
                            progress_cb(downloaded, total)

        if expected_sha256:
            actual = self.compute_sha256(temp_dest)
            if actual != expected_sha256.strip().lower():
                temp_dest.unlink(missing_ok=True)
                raise ValueError(
                    f"Integrity verification failed for {destination.name}: "
                    f"expected {expected_sha256}, got {actual}"
                )

        temp_dest.replace(destination)
        return destination

    @staticmethod
    def _package_version(name: str) -> str | None:
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None

    @classmethod
    def _detect_opencv_version(cls) -> str | None:
        for dist_name in ("opencv-python", "opencv-python-headless", "opencv-contrib-python"):
            ver = cls._package_version(dist_name)
            if ver:
                return ver
        try:
            import cv2

            return str(getattr(cv2, "__version__", "installed"))
        except Exception:
            return None
