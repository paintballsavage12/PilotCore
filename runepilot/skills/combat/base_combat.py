"""Shared base routine for RuneScape Classic combat skills."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, StepResult


class BaseCombatSkill(BaseSkillModule):
    """Shared NPC targeting, health monitoring, and food consumption loop."""

    category = SkillCategory.COMBAT
    calibration_requirements = [
        "Target NPC template image (e.g. npc_goblin, npc_guard)",
        "Health indicator region & bar color",
        "Food item template in inventory (e.g. food_lobster)",
        "Optional death screen template for automatic stop",
    ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        # 1. Health check & automatic food consumption
        safe, food_msg = ctx.combat.ensure_safe_health(
            ctx.frame, ctx.window, ctx.profile, ctx.config
        )
        if not safe:
            return StepResult(
                action_description=food_msg or "Health critical and no food remaining",
                success=False,
                should_stop=True,
                stop_reason=food_msg or "Supplies depleted (food)",
            )
        if food_msg:
            return StepResult(action_description=food_msg, success=True)

        # 2. Optional supply count check (food in inventory)
        food_count = ctx.inventory.count_item_matches(ctx.frame, ctx.profile, "food_lobster")
        if (
            food_count is not None
            and food_count == 0
            and ctx.config.stop_on_supplies_depleted
        ):
            return StepResult(
                action_description="Food supplies depleted — stopping safely",
                success=False,
                should_stop=True,
                stop_reason="Required food supplies depleted",
                supplies_remaining=0,
            )

        # 3. Locate and engage configured NPC
        method = self.get_method(ctx.config.training_method)
        npc_tpl = method.resource_template if method else "npc_goblin"
        match = ctx.combat.find_npc(ctx.frame, ctx.profile, npc_tpl)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"NPC '{npc_tpl}' not detected above confidence threshold",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for NPC '{npc_tpl}'",
                    supplies_remaining=food_count,
                )
            return StepResult(
                action_description=f"Scanning for NPC '{npc_tpl}'",
                success=False,
                supplies_remaining=food_count,
            )

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"engage_{npc_tpl}"
        )
        return StepResult(
            action_description=f"Training {self.display_name} on {npc_tpl} ({match.confidence:.0%})",
            confidence=match.confidence,
            supplies_remaining=food_count,
            completed_cycle=True,
        )
