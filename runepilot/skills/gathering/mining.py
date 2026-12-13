"""Mining skill module (Gathering) — full configurable ore/rock mining routine."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, SkillMethod, StepResult


class MiningSkill(BaseSkillModule):
    skill_id = "mining"
    display_name = "Mining"
    category = SkillCategory.GATHERING
    description = (
        "Mines calibrated ore rocks (Copper, Tin, Iron, Coal, Mithril, Adamantite, Runite) "
        "with automatic banking or power-mining drop management."
    )
    calibration_requirements = [
        "Rock template image (e.g. copper_rock, iron_rock, coal_rock)",
        "30-slot inventory boundaries",
        "Bank booth & Deposit-All interaction points (when banking is enabled)",
    ]

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                method_id="copper_tin",
                label="Copper / Tin Ore (Lvl 1+)",
                min_level=1,
                resource_template="copper_rock",
                default_resource="Copper Ore",
                default_equipment=["Bronze/Rune Pickaxe"],
                calibration_notes="Capture a clear template of an active copper/tin rock.",
            ),
            SkillMethod(
                method_id="iron_ore",
                label="Iron Ore (Lvl 15+)",
                min_level=15,
                resource_template="iron_rock",
                default_resource="Iron Ore",
                default_equipment=["Steel/Rune Pickaxe"],
                calibration_notes="Capture an iron rock template; supports power-mining or banking.",
            ),
            SkillMethod(
                method_id="coal_ore",
                label="Coal (Lvl 30+)",
                min_level=30,
                resource_template="coal_rock",
                default_resource="Coal",
                default_equipment=["Mithril/Rune Pickaxe"],
                calibration_notes="Capture a coal rock template and calibrate bank route.",
            ),
        ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        inv = ctx.inventory.scan_inventory(ctx.frame, ctx.profile)
        if inv is not None and inv.is_full:
            if ctx.config.stop_on_inventory_full:
                return StepResult(
                    action_description="Inventory full — stopping per configuration",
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
                return StepResult(action_description="Dropping mined ore (power-mining)")

        method = self.get_method(ctx.config.training_method)
        template_name = method.resource_template if method else "copper_rock"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, template_name)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Target '{template_name}' not recognized above confidence threshold",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{template_name}'",
                )
            return StepResult(
                action_description=f"Waiting for '{template_name}' to respawn",
                success=False,
            )

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"mine_{template_name}"
        )
        return StepResult(
            action_description=f"Mining {ctx.config.resource_type or template_name} ({match.confidence:.0%})",
            confidence=match.confidence,
            completed_cycle=True,
        )
