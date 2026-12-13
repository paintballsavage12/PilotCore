"""Universal server profile management with import/export and sample profile creation."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from runepilot.core.config_manager import _atomic_write_json
from runepilot.core.models import (
    InteractionPoint,
    Rect,
    ServerProfile,
    TemplateEntry,
    utc_now_iso,
)
from runepilot.paths import AppPaths


class ServerProfileManager:
    """CRUD, validation, and portable JSON import/export for server calibration profiles."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._profiles_dir = paths.server_profiles_dir
        self._images_dir = paths.calibration_images_dir

    def list_profiles(self) -> list[ServerProfile]:
        profiles: list[ServerProfile] = []
        if not self._profiles_dir.exists():
            return profiles
        for file_path in sorted(self._profiles_dir.glob("*.json")):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                profiles.append(ServerProfile.from_dict(data))
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                continue
        return profiles

    def get_profile(self, profile_id: str) -> ServerProfile | None:
        target = self._profiles_dir / f"{profile_id}.json"
        if not target.exists():
            return None
        try:
            return ServerProfile.from_dict(json.loads(target.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            return None

    def save_profile(self, profile: ServerProfile) -> Path:
        profile.updated_at = utc_now_iso()
        target = self._profiles_dir / f"{profile.profile_id}.json"
        _atomic_write_json(target, profile.to_dict())
        return target

    def delete_profile(self, profile_id: str) -> bool:
        target = self._profiles_dir / f"{profile_id}.json"
        if target.exists():
            target.unlink()
            return True
        return False

    def export_profile(self, profile_id: str, destination: Path) -> Path:
        """Export a server profile and any referenced calibration images into a portable JSON bundle."""
        profile = self.get_profile(profile_id)
        if profile is None:
            raise FileNotFoundError(f"Server profile not found: {profile_id}")

        embedded_images: dict[str, str] = {}
        for key, tpl in profile.templates.items():
            img_path = Path(tpl.image_path)
            if img_path.exists() and img_path.is_file():
                embedded_images[key] = base64.b64encode(img_path.read_bytes()).decode("ascii")

        bundle = {
            "format": "runepilot-server-profile-v1",
            "profile": profile.to_dict(),
            "embedded_images": embedded_images,
        }
        _atomic_write_json(destination, bundle)
        return destination

    def import_profile(self, source: Path) -> ServerProfile:
        """Import a portable server profile bundle and restore its calibration images."""
        raw = json.loads(source.read_text(encoding="utf-8"))
        profile_data = raw.get("profile", raw)
        profile = ServerProfile.from_dict(profile_data)
        embedded_images: dict[str, str] = raw.get("embedded_images", {})

        profile_img_dir = self._images_dir / profile.profile_id
        profile_img_dir.mkdir(parents=True, exist_ok=True)

        for key, b64_data in embedded_images.items():
            if key in profile.templates:
                out_path = profile_img_dir / f"{key}.png"
                out_path.write_bytes(base64.b64decode(b64_data))
                profile.templates[key].image_path = str(out_path)

        self.save_profile(profile)
        return profile

    def ensure_default_profiles(self) -> list[ServerProfile]:
        """Ensure a sample uncalibrated server profile exists for new installations."""
        existing = self.list_profiles()
        if existing:
            return existing

        sample = create_sample_server_profile()
        self.save_profile(sample)
        return [sample]


def create_sample_server_profile() -> ServerProfile:
    """Create a clearly documented sample server profile requiring live calibration."""
    return ServerProfile(
        profile_id="sample-rsc-private",
        name="Sample RSC Private Server (Calibration Required)",
        description=(
            "Template profile for a RuneScape Classic-style private server that explicitly "
            "permits automation. Use the Calibration Wizard to select your game window, "
            "capture resource/NPC images, and verify recognition accuracy before training."
        ),
        automation_permitted_acknowledged=False,
        window_title_pattern="OpenRSC",
        is_simulated_profile=False,
        inventory_region=Rect(560, 210, 220, 260),
        inventory_rows=6,
        inventory_cols=5,
        health_region=Rect(560, 20, 140, 22),
        health_bar_color_bgr=[48, 200, 56],
        bank_region=Rect(80, 60, 440, 320),
        skill_interface_region=Rect(560, 170, 220, 300),
        chat_region=Rect(10, 390, 530, 120),
        templates={},
        interaction_points={
            "bank_booth": InteractionPoint(
                name="bank_booth",
                x=260,
                y=180,
                action="left_click",
                description="Bank booth / banker interaction spot (calibrate to your client)",
            ),
            "bank_deposit_all": InteractionPoint(
                name="bank_deposit_all",
                x=460,
                y=340,
                action="left_click",
                description="Bank Deposit-All button (calibrate to your client)",
            ),
            "bank_close": InteractionPoint(
                name="bank_close",
                x=495,
                y=78,
                action="left_click",
                description="Bank close button",
            ),
        },
        min_confidence=0.80,
    )
