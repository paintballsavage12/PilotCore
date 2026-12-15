"""Generates authenticated version-manifest.json, full recovery zip, and SHA256SUMS.txt."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def build_release_artifacts(
    dist_app_dir: Path,
    installer_path: Path,
    output_dir: Path,
    version: str,
    repo: str,
    channel: str = "stable",
    min_compatible_version: str | None = None,
    release_notes: str = "",
    obsolete_files: list[str] | None = None,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_ver = version.lstrip("vV")
    tag = f"v{clean_ver}"
    base_url = f"https://github.com/{repo}/releases/download/{tag}"
    # GitHub Releases publishes the verified full recovery ZIP + installer rather than
    # hundreds of loose files; defaulting min_compatible_version to the release version
    # ensures all existing installs cleanly pull the verified recovery archive.
    effective_min_compat = (min_compatible_version or clean_ver).lstrip("vV")

    # 1. Create full recovery ZIP archive of the built app directory
    recovery_name = f"RunePilot-full-recovery-{tag}.zip"
    recovery_zip = output_dir / recovery_name
    with zipfile.ZipFile(recovery_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(dist_app_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=file_path.relative_to(dist_app_dir).as_posix())

    # 2. Index every file in the built distribution for incremental updates
    files_map: dict[str, dict[str, Any]] = {}
    for file_path in sorted(dist_app_dir.rglob("*")):
        if not file_path.is_file():
            continue
        rel = file_path.relative_to(dist_app_dir).as_posix()
        files_map[rel] = {
            "url": f"{base_url}/{file_path.name}",
            "version": version.lstrip("vV"),
            "sha256": sha256_file(file_path),
            "size": file_path.stat().st_size,
        }

    installer_sha = sha256_file(installer_path) if installer_path.exists() else ""
    recovery_sha = sha256_file(recovery_zip)

    canonical_body = {
        "version": clean_ver,
        "channel": channel,
        "release_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "minimum_compatible_version": effective_min_compat,
        "files": {k: files_map[k] for k in sorted(files_map)},
        "changed_files": sorted(files_map.keys()),
        "obsolete_files": sorted(obsolete_files or []),
        "required_dependencies": [],
        "full_package": {
            "filename": recovery_name,
            "url": f"{base_url}/{recovery_name}",
            "sha256": recovery_sha,
        },
    }
    digest = hashlib.sha256(
        json.dumps(canonical_body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest().lower()

    manifest = {
        **canonical_body,
        "release_notes": release_notes or f"RunePilot {tag} Windows release.",
        "installer_filename": installer_path.name,
        "installer_url": f"{base_url}/{installer_path.name}",
        "installer_sha256": installer_sha,
        "manifest_digest": digest,
    }

    manifest_path = output_dir / "release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # 3. Generate SHA256SUMS.txt
    sums_lines = []
    if installer_path.exists():
        sums_lines.append(f"{installer_sha}  {installer_path.name}")
    sums_lines.append(f"{recovery_sha}  {recovery_name}")
    sums_lines.append(f"{sha256_file(manifest_path)}  {manifest_path.name}")
    sums_path = output_dir / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    return {
        "manifest": manifest_path,
        "checksums": sums_path,
        "recovery_zip": recovery_zip,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate RunePilot release manifest & checksums")
    parser.add_argument("--dist-dir", required=True, help="Path to dist/RunePilot directory")
    parser.add_argument("--installer", required=True, help="Path to RunePilotSetup.exe")
    parser.add_argument("--output-dir", required=True, help="Output directory for release artifacts")
    parser.add_argument("--version", required=True, help="Semantic version (e.g. 1.0.0)")
    parser.add_argument("--repo", default="paintballsavage12/PilotCore", help="GitHub owner/repo")
    parser.add_argument("--channel", default="stable", choices=["stable", "beta"])
    parser.add_argument("--min-compatible", default=None)
    args = parser.parse_args()

    out = build_release_artifacts(
        dist_app_dir=Path(args.dist_dir),
        installer_path=Path(args.installer),
        output_dir=Path(args.output_dir),
        version=args.version,
        repo=args.repo,
        channel=args.channel,
        min_compatible_version=args.min_compatible,
    )
    for k, p in out.items():
        print(f"{k}: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
