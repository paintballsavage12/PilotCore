"""Shared base routine for RuneScape Classic production skills."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, StepResult


class BaseProductionSkill(BaseSkillModule):
    """Shared station-interaction & bank-restock loop for RSC production skills."""

    category = SkillCategory.PRODUCTION
    calibration_requirements = [
        "Production station or item template (e.g. anvil_station, range_station)",
        "30-slot inventory boundaries",
        "Bank booth & Deposit-All interaction points",
    ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        inv = ctx.inventory.scan_inventory(ctx.frame, ctx.profile)
        if inv is not None and inv.used_slots == 0:
            if ctx.config.enable_banking:
                ok, msg = ctx.banking.perform_bank_cycle(ctx.frame, ctx.window, ctx.profile)
                if not ok:
                    return StepResult(
                        action_description=msg,
                        success=False,
                        should_stop=True,
                        stop_reason=msg,
                    )
                return StepResult(action_description=f"Restocking supplies: {msg}")
            if ctx.config.stop_on_supplies_depleted:
                return StepResult(
                    action_description="Required production supplies depleted",
                    success=False,
                    should_stop=True,
                    stop_reason="Required supplies depleted",
                    supplies_remaining=0,
                )

        method = self.get_method(ctx.config.training_method)
        station_tpl = method.resource_template if method else "anvil_station"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, station_tpl)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Station/item '{station_tpl}' not recognized",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{station_tpl}'",
                )
            return StepResult(
                action_description=f"Scanning for '{station_tpl}'",
                success=False,
            )

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"produce_{station_tpl}"
        )
        return StepResult(
            action_description=f"Training {self.display_name} at {station_tpl} ({match.confidence:.0%})",
            confidence=match.confidence,
            supplies_remaining=inv.used_slots if inv else None,
            completed_cycle=True,
        )
