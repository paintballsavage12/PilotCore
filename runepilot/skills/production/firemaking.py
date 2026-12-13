"""Firemaking skill module (Production)."""

from __future__ import annotations

from runepilot.skills.base import SkillMethod
from runepilot.skills.production.base_production import BaseProductionSkill


class FiremakingSkill(BaseProductionSkill):
    skill_id = "firemaking"
    display_name = "Firemaking"
    description = "Lights logs using a tinderbox along a calibrated open-tile lane with bank restocking."

    def available_methods(self) -> list[SkillMethod]:
        return [
            SkillMethod(
                "light_logs",
                "Tinderbox + Logs (Lvl 1+)",
                1,
                "range_station",
                "Normal / Oak / Willow Logs",
                ["Tinderbox"],
                {"Logs": 28},
                "Calibrate tinderbox, log template, and open ground lane on your server.",
            ),
        ]
