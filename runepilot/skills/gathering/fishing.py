"""Fishing skill module (Gathering) — net, bait, harpoon, and cage fishing routines."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, SkillMethod, StepResult


class FishingSkill(BaseSkillModule):
    skill_id = "fishing"
    display_name = "Fishing"
    category = SkillCategory.GATHERING
    description = (
        "Fishes calibrated water spots (Small Net, Fly/Bait, Lobster Pot, Harpoon) "
        "with inventory banking or drop-fishing support."
    )
    calibration_requirements = [
        "Fishing spot template image (fishing_spot)",
        "30-slot inventory boundaries",
        "Bank booth & Deposit-All interaction points (when banking is enabled)",
    ]

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                method_id="net_shrimps",
                label="Small Net – Shrimps/Anchovies (Lvl 1+)",
                min_level=1,
                resource_template="fishing_spot",
                default_resource="Raw Shrimps",
                default_equipment=["Small Fishing Net"],
                calibration_notes="Capture a clear template of the fishing spot animation.",
            ),
            SkillMethod(
                method_id="fly_trout",
                label="Fly Fishing – Trout/Salmon (Lvl 20+)",
                min_level=20,
                resource_template="fishing_spot",
                default_resource="Raw Trout / Salmon",
                default_equipment=["Fly Fishing Rod"],
                default_supplies={"Feathers": 500},
                calibration_notes="Ensure feathers are stocked before starting.",
            ),
            SkillMethod(
                method_id="cage_lobster",
                label="Lobster Pot – Lobsters (Lvl 40+)",
                min_level=40,
                resource_template="fishing_spot",
                default_resource="Raw Lobster",
                default_equipment=["Lobster Pot"],
                calibration_notes="Calibrate fishing spot and nearest bank booth.",
            ),
        ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        inv = ctx.inventory.scan_inventory(ctx.frame, ctx.profile)
        if inv is not None and inv.is_full:
            if ctx.config.stop_on_inventory_full:
                return StepResult(
                    action_description="Inventory full — stopping fishing",
                    should_stop=True,
                    stop_reason="Inventory full",
                )
            if ctx.config.enable_banking:
                ok, msg = ctx.banking.perform_bank_cycle(ctx.frame, ctx.window, ctx.profile)
                if not ok:
                    return StepResult(
                        action_description=msg,
                        success=False,
                        should_stop=True,
                        stop_reason=msg,
                    )
                return StepResult(action_description=msg, completed_cycle=True)
            if ctx.config.drop_when_full and inv.occupied_indices:
                ctx.inventory.drop_slot(ctx.window, ctx.profile, inv.occupied_indices[-1])
                return StepResult(action_description="Dropping caught fish")

        method = self.get_method(ctx.config.training_method)
        template_name = method.resource_template if method else "fishing_spot"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, template_name)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Fishing spot '{template_name}' not detected",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{template_name}'",
                )
            return StepResult(action_description="Scanning for fishing spot", success=False)

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"fish_{template_name}"
        )
        return StepResult(
            action_description=f"Fishing {ctx.config.resource_type or 'Spot'} ({match.confidence:.0%})",
            confidence=match.confidence,
            completed_cycle=True,
        )
