"""Thieving skill module (Other) — pickpocketing NPCs & thieving stalls with health safety."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, SkillMethod, StepResult


class ThievingSkill(BaseSkillModule):
    skill_id = "thieving"
    display_name = "Thieving"
    category = SkillCategory.OTHER
    description = (
        "Pickpockets calibrated NPCs or steals from market stalls with automatic "
        "stun-damage food monitoring and inventory banking/dropping."
    )
    calibration_requirements = [
        "Stall or NPC template image (thieving_stall / npc_guard)",
        "Health indicator region & food template for stun damage",
        "30-slot inventory boundaries",
    ]

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "cake_tea_stall",
                "Market Stall Thieving (Lvl 5+)",
                5,
                "thieving_stall",
                "Stall Loot",
                [],
                {"Food": 6},
                "Capture the market stall template and calibrate inventory.",
            ),
            SkillMethod(
                "pickpocket_guards",
                "Pickpocketing NPCs (Lvl 40+)",
                40,
                "npc_guard",
                "Coins",
                [],
                {"Food": 18},
                "Calibrate NPC template, health bar, and food item template.",
            ),
        ]

    def execute_step(self, ctx: ExecutionContext) -> StepResult:
        safe, food_msg = ctx.combat.ensure_safe_health(
            ctx.frame, ctx.window, ctx.profile, ctx.config
        )
        if not safe:
            return StepResult(
                action_description=food_msg or "Health low and no food remaining",
                success=False,
                should_stop=True,
                stop_reason=food_msg or "Supplies depleted",
            )
        if food_msg:
            return StepResult(action_description=food_msg)

        inv = ctx.inventory.scan_inventory(ctx.frame, ctx.profile)
        if inv is not None and inv.is_full:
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
                return StepResult(action_description="Dropping stall loot")

        method = self.get_method(ctx.config.training_method)
        tpl = method.resource_template if method else "thieving_stall"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, tpl)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Thieving target '{tpl}' not recognized",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{tpl}'",
                )
            return StepResult(action_description=f"Waiting for '{tpl}'", success=False)

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"thieve_{tpl}"
        )
        return StepResult(
            action_description=f"Thieving {tpl} ({match.confidence:.0%})",
            confidence=match.confidence,
            completed_cycle=True,
        )
