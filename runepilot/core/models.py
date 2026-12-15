"""Core domain models for RunePilot."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EngineState(str, Enum):
    IDLE = "Idle"
    RUNNING = "Running"
    PAUSED = "Paused"
    PAUSED_WINDOW_LOST = "Paused (Window Unavailable)"
    PAUSED_MANUAL_PREP = "Paused (Manual Prep Required)"
    STOPPING = "Stopping"
    EMERGENCY_STOPPED = "Emergency Stopped"
    ERROR = "Error"


class SkillCategory(str, Enum):
    COMBAT = "Combat"
    GATHERING = "Gathering"
    PRODUCTION = "Production"
    OTHER = "Other"


class CalibrationStatus(str, Enum):
    UNCALIBRATED = "Uncalibrated"
    PARTIAL = "Needs Calibration"
    CALIBRATED = "Calibrated"
    SIMULATED = "Simulated (Verified)"


@dataclass
class Rect:
    """Screen or window-relative rectangle."""

    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.right and self.y <= py < self.bottom

    def is_valid(self) -> bool:
        return self.width > 0 and self.height > 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> Rect | None:
        if not data:
            return None
        return cls(
            x=int(data.get("x", 0)),
            y=int(data.get("y", 0)),
            width=int(data.get("width", 0)),
            height=int(data.get("height", 0)),
        )


@dataclass
class WindowInfo:
    """Represents a detected game client window."""

    handle: int
    title: str
    bounds: Rect
    is_visible: bool = True
    is_foreground: bool = False
    is_simulated: bool = False


@dataclass
class TemplateEntry:
    """Reference image template captured during server calibration."""

    name: str
    category: str  # resource, npc, item, bank, skill, ui_unexpected, death
    image_path: str
    confidence_threshold: float = 0.80
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TemplateEntry:
        return cls(
            name=str(data["name"]),
            category=str(data.get("category", "resource")),
            image_path=str(data.get("image_path", "")),
            confidence_threshold=float(data.get("confidence_threshold", 0.80)),
            description=str(data.get("description", "")),
        )


@dataclass
class InteractionPoint:
    """Named window-relative interaction coordinate."""

    name: str
    x: int
    y: int
    action: str = "left_click"  # left_click, right_click, double_click
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InteractionPoint:
        return cls(
            name=str(data["name"]),
            x=int(data.get("x", 0)),
            y=int(data.get("y", 0)),
            action=str(data.get("action", "left_click")),
            description=str(data.get("description", "")),
        )


@dataclass
class ServerProfile:
    """Universal, server-agnostic calibration profile for an RSC-style private server."""

    profile_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    name: str = "Untitled Server"
    description: str = ""
    automation_permitted_acknowledged: bool = False
    window_title_pattern: str = ""
    is_simulated_profile: bool = False
    inventory_region: Rect | None = None
    inventory_rows: int = 6
    inventory_cols: int = 5  # Classic 30-slot inventory
    health_region: Rect | None = None
    health_bar_color_bgr: list[int] = field(default_factory=lambda: [48, 200, 56])
    bank_region: Rect | None = None
    skill_interface_region: Rect | None = None
    chat_region: Rect | None = None
    templates: dict[str, TemplateEntry] = field(default_factory=dict)
    interaction_points: dict[str, InteractionPoint] = field(default_factory=dict)
    min_confidence: float = 0.78
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def missing_core_calibrations(self) -> list[str]:
        """List required calibration items not yet configured."""
        missing: list[str] = []
        if not self.window_title_pattern and not self.is_simulated_profile:
            missing.append("Game window title pattern")
        if not self.inventory_region or not self.inventory_region.is_valid():
            missing.append("Inventory boundaries")
        if not self.health_region or not self.health_region.is_valid():
            missing.append("Health indicator region")
        if not self.bank_region or not self.bank_region.is_valid():
            missing.append("Bank interface region")
        if not self.skill_interface_region or not self.skill_interface_region.is_valid():
            missing.append("Skill interface region")
        return missing

    def calibration_status(self) -> CalibrationStatus:
        if self.is_simulated_profile:
            return CalibrationStatus.SIMULATED
        missing = self.missing_core_calibrations()
        if len(missing) == 0 and len(self.templates) > 0:
            return CalibrationStatus.CALIBRATED
        if len(missing) < 5 or len(self.templates) > 0:
            return CalibrationStatus.PARTIAL
        return CalibrationStatus.UNCALIBRATED

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name": self.name,
            "description": self.description,
            "automation_permitted_acknowledged": self.automation_permitted_acknowledged,
            "window_title_pattern": self.window_title_pattern,
            "is_simulated_profile": self.is_simulated_profile,
            "inventory_region": self.inventory_region.to_dict() if self.inventory_region else None,
            "inventory_rows": self.inventory_rows,
            "inventory_cols": self.inventory_cols,
            "health_region": self.health_region.to_dict() if self.health_region else None,
            "health_bar_color_bgr": list(self.health_bar_color_bgr),
            "bank_region": self.bank_region.to_dict() if self.bank_region else None,
            "skill_interface_region": (
                self.skill_interface_region.to_dict() if self.skill_interface_region else None
            ),
            "chat_region": self.chat_region.to_dict() if self.chat_region else None,
            "templates": {k: v.to_dict() for k, v in self.templates.items()},
            "interaction_points": {k: v.to_dict() for k, v in self.interaction_points.items()},
            "min_confidence": self.min_confidence,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ServerProfile:
        return cls(
            profile_id=str(data.get("profile_id", uuid.uuid4().hex[:10])),
            name=str(data.get("name", "Untitled Server")),
            description=str(data.get("description", "")),
            automation_permitted_acknowledged=bool(
                data.get("automation_permitted_acknowledged", False)
            ),
            window_title_pattern=str(data.get("window_title_pattern", "")),
            is_simulated_profile=bool(data.get("is_simulated_profile", False)),
            inventory_region=Rect.from_dict(data.get("inventory_region")),
            inventory_rows=int(data.get("inventory_rows", 6)),
            inventory_cols=int(data.get("inventory_cols", 5)),
            health_region=Rect.from_dict(data.get("health_region")),
            health_bar_color_bgr=list(data.get("health_bar_color_bgr", [48, 200, 56])),
            bank_region=Rect.from_dict(data.get("bank_region")),
            skill_interface_region=Rect.from_dict(data.get("skill_interface_region")),
            chat_region=Rect.from_dict(data.get("chat_region")),
            templates={
                k: TemplateEntry.from_dict(v)
                for k, v in (data.get("templates") or {}).items()
            },
            interaction_points={
                k: InteractionPoint.from_dict(v)
                for k, v in (data.get("interaction_points") or {}).items()
            },
            min_confidence=float(data.get("min_confidence", 0.78)),
            created_at=str(data.get("created_at", utc_now_iso())),
            updated_at=str(data.get("updated_at", utc_now_iso())),
        )


@dataclass
class TrainingConfig:
    """Reusable per-skill training profile."""

    config_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    profile_name: str = "Default Profile"
    skill_id: str = "mining"
    current_level: int = 1
    target_level: int = 20
    training_method: str = ""
    training_location: str = "Configured Spot"
    resource_type: str = ""
    bank_location: str = "Nearest Bank"
    enable_banking: bool = True
    drop_when_full: bool = False
    required_equipment: list[str] = field(default_factory=list)
    required_supplies: dict[str, int] = field(default_factory=dict)
    food_type: str = "Lobster"
    min_health_percent: int = 50
    max_duration_minutes: int = 60
    action_interval_ms: int = 1400
    interval_jitter_ms: int = 250
    stop_on_target_level: bool = True
    stop_on_supplies_depleted: bool = True
    stop_on_inventory_full: bool = False
    stop_on_low_confidence: bool = True
    stop_on_death: bool = True
    stop_on_unexpected_interface: bool = True
    requires_manual_prep: bool = False
    notes: str = ""

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.skill_id:
            errors.append("Skill must be selected.")
        if not (1 <= self.current_level <= 99):
            errors.append("Current level must be between 1 and 99.")
        if not (1 <= self.target_level <= 99):
            errors.append("Target level must be between 1 and 99.")
        if self.target_level <= self.current_level:
            errors.append("Target level must be greater than current level.")
        if not (10 <= self.min_health_percent <= 95):
            errors.append("Minimum health threshold must be between 10% and 95%.")
        if self.max_duration_minutes < 1:
            errors.append("Maximum training duration must be at least 1 minute.")
        if self.action_interval_ms < 200:
            errors.append("Action interval must be at least 200 ms.")
        return errors

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrainingConfig:
        return cls(
            config_id=str(data.get("config_id", uuid.uuid4().hex[:10])),
            profile_name=str(data.get("profile_name", "Default Profile")),
            skill_id=str(data.get("skill_id", "mining")),
            current_level=int(data.get("current_level", 1)),
            target_level=int(data.get("target_level", 20)),
            training_method=str(data.get("training_method", "")),
            training_location=str(data.get("training_location", "Configured Spot")),
            resource_type=str(data.get("resource_type", "")),
            bank_location=str(data.get("bank_location", "Nearest Bank")),
            enable_banking=bool(data.get("enable_banking", True)),
            drop_when_full=bool(data.get("drop_when_full", False)),
            required_equipment=list(data.get("required_equipment", [])),
            required_supplies=dict(data.get("required_supplies", {})),
            food_type=str(data.get("food_type", "Lobster")),
            min_health_percent=int(data.get("min_health_percent", 50)),
            max_duration_minutes=int(data.get("max_duration_minutes", 60)),
            action_interval_ms=int(data.get("action_interval_ms", 1400)),
            interval_jitter_ms=int(data.get("interval_jitter_ms", 250)),
            stop_on_target_level=bool(data.get("stop_on_target_level", True)),
            stop_on_supplies_depleted=bool(data.get("stop_on_supplies_depleted", True)),
            stop_on_inventory_full=bool(data.get("stop_on_inventory_full", False)),
            stop_on_low_confidence=bool(data.get("stop_on_low_confidence", True)),
            stop_on_death=bool(data.get("stop_on_death", True)),
            stop_on_unexpected_interface=bool(
                data.get("stop_on_unexpected_interface", True)
            ),
            requires_manual_prep=bool(data.get("requires_manual_prep", False)),
            notes=str(data.get("notes", "")),
        )


@dataclass
class QueueItem:
    """Single queued skill training job."""

    item_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    config: TrainingConfig = field(default_factory=TrainingConfig)
    status: str = "Pending"  # Pending, Active, Paused, Completed, Failed
    manual_prep_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "config": self.config.to_dict(),
            "status": self.status,
            "manual_prep_note": self.manual_prep_note,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QueueItem:
        return cls(
            item_id=str(data.get("item_id", uuid.uuid4().hex[:10])),
            config=TrainingConfig.from_dict(data.get("config", {})),
            status=str(data.get("status", "Pending")),
            manual_prep_note=str(data.get("manual_prep_note", "")),
        )


@dataclass
class HotkeyConfig:
    """Customizable global/app hotkeys."""

    start: str = "F6"
    pause_resume: str = "F7"
    stop: str = "F8"
    emergency_stop: str = "F9"

    def to_dict(self) -> dict[str, str]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> HotkeyConfig:
        data = data or {}
        return cls(
            start=str(data.get("start", "F6")),
            pause_resume=str(data.get("pause_resume", "F7")),
            stop=str(data.get("stop", "F8")),
            emergency_stop=str(data.get("emergency_stop", "F9")),
        )


@dataclass
class AppSettings:
    """Persistent user settings (stored in Windows %APPDATA%\\RunePilot)."""

    active_server_profile_id: str = ""
    github_repo: str = "paintballsavage12/PilotCore"
    auto_check_updates: bool = True
    auto_download_updates: bool = False
    auto_install_when_idle: bool = False
    notify_update_available: bool = True
    update_channel: str = "stable"  # stable or beta
    test_mode_default: bool = True
    use_simulator: bool = False
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    auto_clean_temp_hours: int = 24
    confirm_destructive_actions: bool = True
    min_recognition_confidence: float = 0.78
    tutorial_completed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "active_server_profile_id": self.active_server_profile_id,
            "github_repo": self.github_repo,
            "auto_check_updates": self.auto_check_updates,
            "auto_download_updates": self.auto_download_updates,
            "auto_install_when_idle": self.auto_install_when_idle,
            "notify_update_available": self.notify_update_available,
            "update_channel": self.update_channel,
            "test_mode_default": self.test_mode_default,
            "use_simulator": self.use_simulator,
            "hotkeys": self.hotkeys.to_dict(),
            "auto_clean_temp_hours": self.auto_clean_temp_hours,
            "confirm_destructive_actions": self.confirm_destructive_actions,
            "min_recognition_confidence": self.min_recognition_confidence,
            "tutorial_completed": self.tutorial_completed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> AppSettings:
        data = data or {}
        channel = str(data.get("update_channel", "stable")).lower()
        if channel not in ("stable", "beta"):
            channel = "stable"
        repo = str(data.get("github_repo", "paintballsavage12/PilotCore")).strip()
        if repo.lower() == "paintballsavage12/runepilot":
            repo = "paintballsavage12/PilotCore"
        return cls(
            active_server_profile_id=str(data.get("active_server_profile_id", "")),
            github_repo=repo,
            auto_check_updates=bool(data.get("auto_check_updates", True)),
            auto_download_updates=bool(data.get("auto_download_updates", False)),
            auto_install_when_idle=bool(data.get("auto_install_when_idle", False)),
            notify_update_available=bool(data.get("notify_update_available", True)),
            update_channel=channel,
            test_mode_default=bool(data.get("test_mode_default", True)),
            use_simulator=bool(data.get("use_simulator", False)),
            hotkeys=HotkeyConfig.from_dict(data.get("hotkeys")),
            auto_clean_temp_hours=int(data.get("auto_clean_temp_hours", 24)),
            confirm_destructive_actions=bool(
                data.get("confirm_destructive_actions", True)
            ),
            min_recognition_confidence=float(
                data.get("min_recognition_confidence", 0.78)
            ),
            tutorial_completed=bool(data.get("tutorial_completed", False)),
        )


@dataclass
class TelemetrySnapshot:
    """Real-time dashboard telemetry.

    Fields that cannot be reliably detected are explicitly None so the UI marks
    them as 'Unavailable (Calibration Required)' rather than fabricating numbers.
    """

    game_connected: bool = False
    game_window_title: str = "Not Connected"
    engine_state: EngineState = EngineState.IDLE
    test_mode: bool = True
    simulated_mode: bool = False
    selected_skill: str | None = None
    current_level: int | None = None
    target_level: int | None = None
    xp_gained: int | None = None
    xp_per_hour: float | None = None
    runtime_seconds: float = 0.0
    inventory_used: int | None = None
    inventory_capacity: int = 30
    supplies_remaining: int | None = None
    health_percent: float | None = None
    completed_tasks: int = 0
    current_action: str = "Idle"
    last_confidence: float | None = None
    last_error: str | None = None
