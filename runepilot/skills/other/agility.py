"""Agility skill module (Other) — configurable obstacle courses with health monitoring."""

from __future__ import annotations

from runepilot.core.models import SkillCategory
from runepilot.skills.base import BaseSkillModule, ExecutionContext, SkillMethod, StepResult


class AgilitySkill(BaseSkillModule):
    skill_id = "agility"
    display_name = "Agility"
    category = SkillCategory.OTHER
    description = (
        "Traverses calibrated RSC agility obstacles (Gnome, Barbarian, Wilderness courses) "
        "with automatic health monitoring and food consumption."
    )
    calibration_requirements = [
        "Agility obstacle template image (agility_obstacle)",
        "Health indicator region & food template for failed-obstacle damage",
    ]

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "gnome_course",
                "Gnome Agility Course (Lvl 1+)",
                1,
                "agility_obstacle",
                "Agility Obstacles",
                [],
                {"Food": 6},
                "Capture templates for each obstacle in sequence on your server.",
            ),
            SkillMethod(
                "barbarian_course",
                "Barbarian Outpost Course (Lvl 35+)",
                35,
                "agility_obstacle",
                "Barbarian Obstacles",
                [],
                {"Food": 12},
                "Calibrate obstacle templates and food consumption threshold.",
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

        method = self.get_method(ctx.config.training_method)
        tpl = method.resource_template if method else "agility_obstacle"
        match = ctx.recognition.match_by_name(ctx.frame, ctx.profile, tpl)
        if match is None:
            if ctx.config.stop_on_low_confidence:
                return StepResult(
                    action_description=f"Obstacle '{tpl}' not recognized",
                    success=False,
                    should_stop=True,
                    stop_reason=f"Low recognition confidence for '{tpl}'",
                )
            return StepResult(action_description="Scanning for next obstacle", success=False)

        cx, cy = match.center
        ctx.input_controller.click_window_point(
            ctx.window, cx, cy, button="left", label=f"agility_{tpl}"
        )
        return StepResult(
            action_description=f"Navigating Agility obstacle ({match.confidence:.0%})",
            confidence=match.confidence,
            completed_cycle=True,
        )
