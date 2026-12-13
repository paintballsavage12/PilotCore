"""Shared thread-safe automation engine with strict safety guardrails.

Enforces:
- Single active routine lock (never runs multiple routines simultaneously).
- Server automation-permission acknowledgement check before starting.
- Immediate emergency stop via threading.Event.
- Automatic pause when the target game window becomes unavailable.
- Automatic stop when unexpected interfaces, moderation challenges, or death appear.
- Honest telemetry: statistics that cannot be reliably detected remain None.
"""

from __future__ import annotations

import threading
import time
from typing import Callable

from runepilot.core.activity_logger import ActivityLogger
from runepilot.core.banking_manager import BankingManager
from runepilot.core.combat_manager import CombatManager
from runepilot.core.input_controller import InputController
from runepilot.core.inventory_manager import InventoryManager
from runepilot.core.models import (
    EngineState,
    QueueItem,
    ServerProfile,
    TelemetrySnapshot,
    TrainingConfig,
)
from runepilot.core.screen_recognition import ScreenRecognition
from runepilot.core.training_queue import TrainingQueueManager
from runepilot.core.window_manager import WindowManager
from runepilot.simulator.environment import SimulatedRSCEnvironment
from runepilot.skills import SkillRegistry
from runepilot.skills.base import ExecutionContext


class AutomationEngine:
    """Orchestrates single-skill and queued skill training safely in a worker thread."""

    def __init__(
        self,
        logger: ActivityLogger,
        window_manager: WindowManager,
        recognition: ScreenRecognition,
        input_controller: InputController,
        inventory: InventoryManager,
        banking: BankingManager,
        combat: CombatManager,
        skill_registry: SkillRegistry,
        queue_manager: TrainingQueueManager,
        simulator: SimulatedRSCEnvironment | None = None,
    ) -> None:
        self._logger = logger
        self._window_manager = window_manager
        self._recognition = recognition
        self._input = input_controller
        self._inventory = inventory
        self._banking = banking
        self._combat = combat
        self._skills = skill_registry
        self._queue = queue_manager
        self._simulator = simulator

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._emergency_event = threading.Event()
        self._pause_event = threading.Event()
        self._worker: threading.Thread | None = None

        self._state = EngineState.IDLE
        self._active_profile: ServerProfile | None = None
        self._active_config: TrainingConfig | None = None
        self._active_queue_item: QueueItem | None = None
        self._running_queue = False

        self._started_at: float | None = None
        self._sim_start_xp: int | None = None
        self._completed_tasks = 0
        self._current_action = "Idle"
        self._last_confidence: float | None = None
        self._last_error: str | None = None
        self._last_inv_used: int | None = None
        self._last_inv_cap: int = 30
        self._last_supplies: int | None = None
        self._last_hp: float | None = None

        self._telemetry_listeners: list[Callable[[TelemetrySnapshot], None]] = []

    @property
    def state(self) -> EngineState:
        with self._lock:
            return self._state

    def is_active(self) -> bool:
        with self._lock:
            return self._state in (
                EngineState.RUNNING,
                EngineState.PAUSED,
                EngineState.PAUSED_WINDOW_LOST,
                EngineState.PAUSED_MANUAL_PREP,
            )

    def subscribe_telemetry(self, callback: Callable[[TelemetrySnapshot], None]) -> None:
        with self._lock:
            if callback not in self._telemetry_listeners:
                self._telemetry_listeners.append(callback)

    def set_profile(self, profile: ServerProfile | None) -> None:
        with self._lock:
            self._active_profile = profile
            if profile is not None:
                self._window_manager.set_title_pattern(profile.window_title_pattern)
        self._emit_telemetry()

    def set_test_mode(self, enabled: bool) -> None:
        self._input.set_test_mode(enabled)
        self._logger.info(
            "Engine",
            f"Recognition-only Test Mode {'ENABLED (no game input sent)' if enabled else 'DISABLED (input active)'}",
        )
        self._emit_telemetry()

    def validate_start(
        self, config: TrainingConfig, profile: ServerProfile | None
    ) -> list[str]:
        """Validate pre-flight safety and configuration before starting a routine."""
        errors: list[str] = []
        if self.is_active():
            errors.append("Another training routine is already active. Stop it before starting a new one.")
        if profile is None:
            errors.append("No server profile is selected.")
        else:
            if not profile.automation_permitted_acknowledged:
                errors.append(
                    "Confirm that the selected private server permits automation in Server Profiles."
                )
        skill = self._skills.get(config.skill_id)
        if skill is None:
            errors.append(f"Unknown skill: {config.skill_id}")
        errors.extend(config.validate())
        return errors

    def start_training(
        self,
        config: TrainingConfig,
        profile: ServerProfile | None = None,
        queue_mode: bool = False,
        queue_item: QueueItem | None = None,
    ) -> tuple[bool, str]:
        """Start a single training routine or queue execution in a dedicated worker thread."""
        with self._lock:
            prof = profile or self._active_profile
            errors = self.validate_start(config, prof)
            if errors:
                msg = "; ".join(errors)
                self._last_error = msg
                self._logger.warning("Engine", f"Start blocked: {msg}")
                self._emit_telemetry()
                return False, msg

            assert prof is not None
            self._active_profile = prof
            self._active_config = config
            self._active_queue_item = queue_item
            self._running_queue = queue_mode
            self._stop_event.clear()
            self._emergency_event.clear()
            self._pause_event.clear()
            self._state = EngineState.RUNNING
            self._started_at = time.monotonic()
            self._last_error = None
            self._current_action = f"Starting {config.skill_id.title()}"
            if self._window_manager.is_simulated and self._simulator is not None:
                self._sim_start_xp = self._simulator.xp_total
            else:
                self._sim_start_xp = None

            self._worker = threading.Thread(
                target=self._run_loop, name="RunePilot-EngineWorker", daemon=True
            )
            self._worker.start()

        self._logger.success(
            "Engine",
            f"Started {config.skill_id.title()} training ({'Test Mode' if self._input.test_mode else 'Active'})",
        )
        self._emit_telemetry()
        return True, "Training started"

    def start_queue(self, profile: ServerProfile | None = None) -> tuple[bool, str]:
        """Start executing the configured multi-skill training queue."""
        prof = profile or self._active_profile
        item, pause_reason = self._queue.next_ready_task(prof)
        if item is None:
            return False, "No pending tasks in the Training Queue."
        if pause_reason is not None:
            with self._lock:
                self._state = EngineState.PAUSED_MANUAL_PREP
                self._current_action = pause_reason
            self._logger.warning("Queue", pause_reason)
            self._emit_telemetry()
            return False, pause_reason

        self._queue.set_status(item.item_id, "Active")
        return self.start_training(
            item.config, profile=prof, queue_mode=True, queue_item=item
        )

    def pause(self) -> None:
        with self._lock:
            if self._state == EngineState.RUNNING:
                self._pause_event.set()
                self._state = EngineState.PAUSED
                self._current_action = "Paused by user"
                self._logger.info("Engine", "Training paused.")
        self._emit_telemetry()

    def resume(self) -> None:
        with self._lock:
            if self._state in (
                EngineState.PAUSED,
                EngineState.PAUSED_WINDOW_LOST,
                EngineState.PAUSED_MANUAL_PREP,
            ):
                self._pause_event.clear()
                self._state = EngineState.RUNNING
                self._current_action = "Resuming training"
                self._logger.info("Engine", "Training resumed.")
        self._emit_telemetry()

    def toggle_pause_resume(self) -> None:
        if self.state == EngineState.RUNNING:
            self.pause()
        elif self.state in (
            EngineState.PAUSED,
            EngineState.PAUSED_WINDOW_LOST,
            EngineState.PAUSED_MANUAL_PREP,
        ):
            self.resume()

    def stop(self, reason: str = "Stopped by user") -> None:
        with self._lock:
            if not self.is_active():
                return
            self._state = EngineState.STOPPING
            self._stop_event.set()
            self._pause_event.clear()
            self._current_action = reason
            worker = self._worker
        if worker and worker.is_alive() and threading.current_thread() is not worker:
            worker.join(timeout=2.5)
        with self._lock:
            if self._state != EngineState.EMERGENCY_STOPPED:
                self._state = EngineState.IDLE
            self._running_queue = False
        self._logger.info("Engine", reason)
        self._emit_telemetry()

    def emergency_stop(self, reason: str = "Emergency stop triggered") -> None:
        """Immediately halt all automation and input."""
        with self._lock:
            self._emergency_event.set()
            self._stop_event.set()
            self._pause_event.clear()
            self._state = EngineState.EMERGENCY_STOPPED
            self._running_queue = False
            self._current_action = reason
            self._last_error = reason
            worker = self._worker
        if worker and worker.is_alive() and threading.current_thread() is not worker:
            worker.join(timeout=1.5)
        self._logger.error("Safety", f"EMERGENCY STOP: {reason}")
        self._emit_telemetry()

    def run_single_tick(self) -> bool:
        """Execute one deterministic tick (also callable directly in automated tests).

        Returns True if the routine should continue, False if it stopped.
        """
        with self._lock:
            if self._emergency_event.is_set() or self._stop_event.is_set():
                return False
            profile = self._active_profile
            config = self._active_config

        if profile is None or config is None:
            return False

        # Duration limit check
        if self._started_at is not None:
            elapsed_min = (time.monotonic() - self._started_at) / 60.0
            if elapsed_min >= config.max_duration_minutes:
                self._finish_current_routine("Reached maximum configured training duration")
                return False

        # Target level check (reliable when simulator or calibrated level detection is active)
        detected_level = self._detect_current_level()
        if (
            config.stop_on_target_level
            and detected_level is not None
            and detected_level >= config.target_level
        ):
            self._finish_current_routine(
                f"Reached target level {config.target_level} for {config.skill_id.title()}"
            )
            return False

        # Window availability check — auto-pause when game window is unavailable
        window = self._window_manager.get_active_window()
        if window is None or not window.is_visible:
            with self._lock:
                if self._state != EngineState.PAUSED_WINDOW_LOST:
                    self._state = EngineState.PAUSED_WINDOW_LOST
                    self._current_action = "Game window unavailable — auto-paused"
                    self._logger.warning(
                        "Safety", "Game window became unavailable. Automation paused automatically."
                    )
            self._emit_telemetry()
            return True

        with self._lock:
            if self._state == EngineState.PAUSED_WINDOW_LOST:
                self._state = EngineState.RUNNING
                self._logger.info("Safety", "Game window restored — resuming automation.")

        frame = self._recognition.capture_window(window)
        if frame is None:
            with self._lock:
                self._current_action = "Screen capture failed — waiting"
            self._emit_telemetry()
            return True

        # Safety check 1: Unexpected interface / CAPTCHA / moderation challenge
        if config.stop_on_unexpected_interface:
            unexpected = self._recognition.detect_unexpected_interface(frame, profile)
            if unexpected is not None:
                self._halt_on_safety(
                    f"Unexpected interface detected ({unexpected.template_name}) — stopped safely"
                )
                return False

        # Safety check 2: Character death detection
        if config.stop_on_death:
            death = self._recognition.detect_death(frame, profile)
            if death is not None:
                self._halt_on_safety("Character death detected — stopped safely")
                return False

        # Refresh reliable telemetry from frame
        inv_snap = self._inventory.scan_inventory(frame, profile)
        hp = self._combat.read_health_percent(frame, profile)
        with self._lock:
            if inv_snap is not None:
                self._last_inv_used = inv_snap.used_slots
                self._last_inv_cap = inv_snap.capacity
            self._last_hp = hp

        skill = self._skills.get(config.skill_id)
        if skill is None:
            self._halt_on_safety(f"Missing skill module: {config.skill_id}")
            return False

        ctx = ExecutionContext(
            frame=frame,
            window=window,
            profile=profile,
            config=config,
            recognition=self._recognition,
            input_controller=self._input,
            inventory=self._inventory,
            banking=self._banking,
            combat=self._combat,
        )
        result = skill.execute_step(ctx)

        with self._lock:
            self._current_action = result.action_description
            if result.confidence is not None:
                self._last_confidence = result.confidence
            if result.supplies_remaining is not None:
                self._last_supplies = result.supplies_remaining

        if result.should_stop:
            self._halt_on_safety(result.stop_reason or result.action_description)
            return False

        self._emit_telemetry()
        return True

    def _run_loop(self) -> None:
        while not self._stop_event.is_set() and not self._emergency_event.is_set():
            if self._pause_event.is_set():
                time.sleep(0.15)
                continue

            try:
                should_continue = self.run_single_tick()
            except Exception as exc:
                self._halt_on_safety(f"Unhandled engine error: {exc}")
                return

            if not should_continue:
                if self._running_queue and not self._emergency_event.is_set():
                    if self._advance_queue():
                        continue
                return

            with self._lock:
                cfg = self._active_config
            delay = self._input.compute_delay_seconds(
                cfg.action_interval_ms if cfg else 1200,
                cfg.interval_jitter_ms if cfg else 200,
            )
            self._stop_event.wait(timeout=delay)

    def _finish_current_routine(self, reason: str) -> None:
        with self._lock:
            self._completed_tasks += 1
            self._current_action = reason
            if self._active_queue_item is not None:
                self._queue.set_status(self._active_queue_item.item_id, "Completed")
            if not self._running_queue:
                self._state = EngineState.IDLE
        self._logger.success("Engine", reason)
        self._emit_telemetry()

    def _advance_queue(self) -> bool:
        next_item, pause_reason = self._queue.next_ready_task(self._active_profile)
        if next_item is None:
            with self._lock:
                self._running_queue = False
                self._state = EngineState.IDLE
                self._current_action = "Training Queue completed"
            self._logger.success("Queue", "All queued training tasks completed.")
            self._emit_telemetry()
            return False

        if pause_reason is not None:
            with self._lock:
                self._pause_event.set()
                self._state = EngineState.PAUSED_MANUAL_PREP
                self._active_queue_item = next_item
                self._active_config = next_item.config
                self._current_action = pause_reason
            self._logger.warning("Queue", pause_reason)
            self._emit_telemetry()
            return True

        with self._lock:
            self._active_queue_item = next_item
            self._active_config = next_item.config
            self._queue.set_status(next_item.item_id, "Active")
            self._started_at = time.monotonic()
            self._current_action = f"Advancing queue to {next_item.config.skill_id.title()}"
        self._logger.info("Queue", f"Advancing queue to {next_item.config.skill_id.title()}")
        self._emit_telemetry()
        return True

    def _halt_on_safety(self, reason: str) -> None:
        with self._lock:
            self._stop_event.set()
            self._running_queue = False
            self._state = EngineState.IDLE
            self._last_error = reason
            self._current_action = reason
            if self._active_queue_item is not None:
                self._queue.set_status(self._active_queue_item.item_id, "Paused")
        self._logger.warning("Safety", reason)
        self._emit_telemetry()

    def _detect_current_level(self) -> int | None:
        if self._window_manager.is_simulated and self._simulator is not None:
            return self._simulator.current_level
        return None

    def get_telemetry(self) -> TelemetrySnapshot:
        """Build an honest TelemetrySnapshot marking undetectable stats as None."""
        win = self._window_manager.get_active_window()
        with self._lock:
            runtime = (
                time.monotonic() - self._started_at
                if self._started_at is not None and self.is_active()
                else 0.0
            )
            xp_gained: int | None = None
            xp_per_hour: float | None = None
            current_level: int | None = (
                self._active_config.current_level if self._active_config else None
            )

            if self._window_manager.is_simulated and self._simulator is not None:
                current_level = self._simulator.current_level
                if self._sim_start_xp is not None:
                    xp_gained = max(0, self._simulator.xp_total - self._sim_start_xp)
                    if runtime >= 1.0:
                        xp_per_hour = round(xp_gained / (runtime / 3600.0), 1)

            return TelemetrySnapshot(
                game_connected=win is not None and win.is_visible,
                game_window_title=win.title if win else "Not Connected",
                engine_state=self._state,
                test_mode=self._input.test_mode,
                simulated_mode=self._window_manager.is_simulated,
                selected_skill=(
                    self._active_config.skill_id.title() if self._active_config else None
                ),
                current_level=current_level,
                target_level=(
                    self._active_config.target_level if self._active_config else None
                ),
                xp_gained=xp_gained,
                xp_per_hour=xp_per_hour,
                runtime_seconds=runtime,
                inventory_used=self._last_inv_used,
                inventory_capacity=self._last_inv_cap,
                supplies_remaining=self._last_supplies,
                health_percent=self._last_hp,
                completed_tasks=self._completed_tasks,
                current_action=self._current_action,
                last_confidence=self._last_confidence,
                last_error=self._last_error,
            )

    def _emit_telemetry(self) -> None:
        snap = self.get_telemetry()
        with self._lock:
            listeners = list(self._telemetry_listeners)
        for listener in listeners:
            try:
                listener(snap)
            except Exception:
                pass
