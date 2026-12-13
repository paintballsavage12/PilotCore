"""Tests covering all 18 RSC skills, AutomationEngine safety stops, and TrainingQueue."""

from __future__ import annotations

from runepilot.core.automation_engine import AutomationEngine
from runepilot.core.models import EngineState, SkillCategory, TrainingConfig


EXPECTED_18_SKILLS = {
    # Combat (7)
    "attack", "strength", "defence", "hits", "ranged", "prayer", "magic",
    # Gathering (3)
    "mining", "fishing", "woodcutting",
    # Production (6)
    "smithing", "cooking", "crafting", "fletching", "herblaw", "firemaking",
    # Other (2)
    "agility", "thieving",
}


def _make_engine(sim_stack) -> AutomationEngine:
    eng = AutomationEngine(
        logger=sim_stack["logger"],
        window_manager=sim_stack["window_manager"],
        recognition=sim_stack["recognition"],
        input_controller=sim_stack["input"],
        inventory=sim_stack["inventory"],
        banking=sim_stack["banking"],
        combat=sim_stack["combat"],
        skill_registry=sim_stack["registry"],
        queue_manager=sim_stack["queue_manager"],
        simulator=sim_stack["sim"],
    )
    eng.set_profile(sim_stack["profile"])
    return eng


def test_all_18_rsc_skills_registered_and_executable(sim_stack) -> None:
    registry = sim_stack["registry"]
    all_ids = {s.skill_id for s in registry.all_skills()}
    assert all_ids == EXPECTED_18_SKILLS
    assert len(registry.by_category(SkillCategory.COMBAT)) == 7
    assert len(registry.by_category(SkillCategory.GATHERING)) == 3
    assert len(registry.by_category(SkillCategory.PRODUCTION)) == 6
    assert len(registry.by_category(SkillCategory.OTHER)) == 2

    engine = _make_engine(sim_stack)
    sim = sim_stack["sim"]
    prof = sim_stack["profile"]

    for skill in registry.all_skills():
        sim.health_percent = 100.0
        sim.is_dead = False
        sim.unexpected_interface_open = False
        sim.inventory_slots = [None] * 30
        sim.inventory_slots[0] = "food_lobster"
        sim.inventory_slots[1] = "food_lobster"

        cfg = skill.default_config()
        cfg.current_level = 1
        cfg.target_level = 99
        engine._active_config = cfg
        engine._active_profile = prof
        engine._stop_event.clear()
        engine._emergency_event.clear()
        engine._state = EngineState.RUNNING

        continued = engine.run_single_tick()
        assert continued is True, f"Skill {skill.skill_id} stopped unexpectedly: {engine.get_telemetry().current_action}"


def test_gathering_banking_cycle_in_simulator(sim_stack) -> None:
    engine = _make_engine(sim_stack)
    sim = sim_stack["sim"]
    prof = sim_stack["profile"]

    # Fill all 30 inventory slots to trigger automatic banking
    sim.inventory_slots = ["copper_ore"] * 30
    cfg = sim_stack["registry"].get("mining").default_config()
    cfg.target_level = 99
    cfg.enable_banking = True

    engine._active_config = cfg
    engine._active_profile = prof
    engine._state = EngineState.RUNNING

    # Tick 1 opens bank; Tick 2 deposits all & closes bank
    assert engine.run_single_tick() is True
    assert sim.bank_open is True
    assert engine.run_single_tick() is True
    assert sim.bank_open is False
    assert sim.inventory_count() < 30


def test_engine_safety_guardrails(sim_stack) -> None:
    engine = _make_engine(sim_stack)
    sim = sim_stack["sim"]
    prof = sim_stack["profile"]
    cfg = sim_stack["registry"].get("woodcutting").default_config()
    cfg.target_level = 99

    # 1. Refuses start if automation permission not acknowledged
    prof.automation_permitted_acknowledged = False
    ok, msg = engine.start_training(cfg, prof)
    assert not ok
    assert "permits automation" in msg.lower()
    prof.automation_permitted_acknowledged = True

    # 2. Auto-pause when game window becomes unavailable
    engine._active_config = cfg
    engine._active_profile = prof
    engine._state = EngineState.RUNNING
    sim.window_available = False
    assert engine.run_single_tick() is True
    assert engine.state == EngineState.PAUSED_WINDOW_LOST
    sim.window_available = True
    assert engine.run_single_tick() is True
    assert engine.state == EngineState.RUNNING

    # 3. Auto-stop when unexpected interface appears
    sim.unexpected_interface_open = True
    assert engine.run_single_tick() is False
    assert engine.state == EngineState.IDLE
    sim.unexpected_interface_open = False

    # 4. Auto-stop when character death is detected
    engine._stop_event.clear()
    engine._state = EngineState.RUNNING
    sim.is_dead = True
    assert engine.run_single_tick() is False
    assert engine.state == EngineState.IDLE
    sim.is_dead = False

    # 5. Emergency stop immediately halts
    engine._stop_event.clear()
    engine._state = EngineState.RUNNING
    engine.emergency_stop("F9 pressed")
    assert engine.state == EngineState.EMERGENCY_STOPPED


def test_training_queue_reordering_and_manual_prep_pause(sim_stack) -> None:
    qm = sim_stack["queue_manager"]
    prof = sim_stack["profile"]

    wc = TrainingConfig(skill_id="woodcutting", current_level=15, target_level=60)
    fm = TrainingConfig(
        skill_id="firemaking",
        current_level=15,
        target_level=60,
        requires_manual_prep=True,
    )
    i1 = qm.add_task(wc)
    i2 = qm.add_task(fm, manual_prep_note="Equip tinderbox and withdraw logs")

    # Reorder up
    assert qm.move_task(i2.item_id, -1) is True
    assert qm.items[0].item_id == i2.item_id

    # Manual prep task triggers pause reason
    next_item, pause_reason = qm.next_ready_task(prof)
    assert next_item is not None and next_item.item_id == i2.item_id
    assert pause_reason is not None and "manual preparation" in pause_reason.lower()

    # Move back so Woodcutting is first and ready
    assert qm.move_task(i1.item_id, -1) is True
    next_item2, pause_reason2 = qm.next_ready_task(prof)
    assert next_item2 is not None and next_item2.item_id == i1.item_id
    assert pause_reason2 is None
