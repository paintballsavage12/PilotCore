"""Woodcutting skill module (Gathering) — Normal, Oak, Willow, Maple, Yew, Magic trees."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, SkillMethod, StepResult


class WoodcuttingSkill(BaseSkillModule):
    skill_id = "woodcutting"
    display_name = "Woodcutting"
    category = SkillCategory.GATHERING
    description = (
        "Chops calibrated RSC trees (Normal, Oak, Willow, Maple, Yew, Magic) "
        "with automatic banking or power-chopping drop cycles."
    )
    calibration_requirements = [
        "Tree template image (e.g. oak_tree, willow_tree)",
        "30-slot inventory boundaries",
        "Bank booth & Deposit-All interaction points (when banking is enabled)",
    ]

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                method_id="oak_trees",
                label="Oak Trees (Lvl 15+)",
                min_level=15,
                resource_template="oak_tree",
                default_resource="Oak Logs",
                default_equipment=["Steel/Rune Axe"],
                calibration_notes="Capture a clear template of an uncut Oak tree.",
            ),
            SkillMethod(
                method_id="willow_trees",
                label="Willow Trees (Lvl 30+)",
                min_level=30,
                resource_template="willow_tree",
                default_resource="Willow Logs",
                default_equipment=["Mithril/Rune Axe"],
                calibration_notes="Capture a clear template of a Willow tree near your bank.",
            ),
        ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        inv = ctx.inventory.scan_inventory(ctx.frame, ctx.profile)
        if inv is not None and inv.is_full:
            if ctx.config.stop_on_inventory_full:
                return StepResult(
                    action_description="Inventory full — stopping woodcutting",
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
                return StepResult(action_description="Dropping logs (power-chopping)")

        method = self.get_method(ctx.config.training_method)
        template_name = method.resource_template if method else "oak_tree"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, template_name)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Tree '{template_name}' not recognized",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{template_name}'",
                )
            return StepResult(action_description=f"Waiting for '{template_name}' respawn", success=False)

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"chop_{template_name}"
        )
        return StepResult(
            action_description=f"Chopping {ctx.config.resource_type or template_name} ({match.confidence:.0%})",
            confidence=match.confidence,
            completed_cycle=True,
        )
