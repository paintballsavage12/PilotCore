"""Interactive Getting Started Tutorial dialog for RunePilot.

Walks new users through every core workflow (Dashboard & Simulator, Server Profiles,
Visual Calibration Wizard, All 18 RSC Skills, Training Queue, Safety & Hotkeys, and
In-App Updates) while providing a prominent 'Skip Tutorial' button for experienced users.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from runepilot.ui.theme import PALETTE, STYLESHEET


@dataclass(frozen=True)
class TutorialStep:
    badge: str
    title: str
    summary: str
    bullets: tuple[str, ...]
    tip: str
    target_page: str
    target_page_label: str


TUTORIAL_STEPS: tuple[TutorialStep, ...] = (
    TutorialStep(
        badge="STEP 1 OF 7  •  OVERVIEW & SAFE TESTING",
        title="Welcome to RunePilot",
        summary=(
            "RunePilot is a universal RuneScape Classic training client designed for private "
            "servers that allow automation. Everything starts safely from the Dashboard."
        ),
        bullets=(
            "Test Mode (Preview Only) is enabled by default — RunePilot detects targets and logs decisions without sending real mouse clicks until you uncheck it.",
            "Simulated RSC Environment lets you practice every skill, calibration, and queue flow offline before touching a live game client.",
            "The top bar always shows your active Server Profile, current mode, and a one-click Emergency Stop button.",
        ),
        tip="New here? Toggle 'Simulated RSC Environment' on the Dashboard to try a full training run risk-free.",
        target_page="dashboard",
        target_page_label="Open Dashboard",
    ),
    TutorialStep(
        badge="STEP 2 OF 7  •  SERVER PROFILES",
        title="Create or Select a Server Profile",
        summary=(
            "Every private server has slightly different window titles, HUD layouts, and colors. "
            "Server Profiles keep each server's calibration separate and reusable."
        ),
        bullets=(
            "Open Server Profiles to create a new profile for your RSC private server or activate an existing one.",
            "Confirm that automation is permitted on that server before running live input.",
            "Use Export / Import JSON to back up your calibrated profiles or share them across machines.",
        ),
        tip="One server profile stores all UI boundaries, captured templates, and interaction points for that server.",
        target_page="profiles",
        target_page_label="Open Server Profiles",
    ),
    TutorialStep(
        badge="STEP 3 OF 7  •  CALIBRATION WIZARD",
        title="Set Regions Visually with One Click",
        summary=(
            "Before RunePilot can see your inventory, health bar, bank, or resources, calibrate "
            "your active server profile in the Calibration Wizard."
        ),
        bullets=(
            "1. Select your game window in Step 1 and click 'Attach Selected Window'.",
            "2. Click 'Select on Screen' next to Inventory, Health, Bank, and Skill regions — drag a purple box on the captured game frame and click Confirm.",
            "3. Capture resource/NPC/item templates (e.g. copper_rock, npc_goblin) using 'Select on Screen' + 'Capture From Game Window'.",
            "4. Use 'Pick Point' to click bank booths or Deposit-All spots, then run the read-only Recognition Accuracy Test.",
        ),
        tip="Need to open your bank before selecting it? Open it in-game and click 'Refresh Capture' inside the picker dialog.",
        target_page="calibration",
        target_page_label="Open Calibration Wizard",
    ),
    TutorialStep(
        badge="STEP 4 OF 7  •  ALL 18 RSC SKILLS",
        title="Configure Any Skill & Save Reusable Profiles",
        summary=(
            "All 18 RuneScape Classic skills are organized on the left sidebar under Combat, "
            "Gathering, Production, and Other Skills."
        ),
        bullets=(
            "Choose a skill, set your Current Level and Target Level, and pick your training method, resource type, and location.",
            "Configure Banking vs. Drop When Full, food type, minimum health threshold, and stop conditions.",
            "Click 'Save Profile' to reuse your setup later, 'Start Training' to run immediately, or 'Add to Queue' to chain it.",
        ),
        tip="RunePilot automatically validates your settings (target level > current level, safe health threshold, calibrated server) before starting.",
        target_page="gathering",
        target_page_label="Open Gathering Skills",
    ),
    TutorialStep(
        badge="STEP 5 OF 7  •  TRAINING QUEUE",
        title="Chain Multiple Skills Automatically",
        summary=(
            "Want to train Mining to 30, then Smithing to 25, then Fishing to 40? Add each "
            "configured skill to the Training Queue."
        ),
        bullets=(
            "Reorder queued tasks with Move Up / Move Down or remove tasks anytime.",
            "RunePilot automatically advances to the next skill when the current target level is reached.",
            "Enable 'Requires Manual Prep' on a task if you need to walk to a new town or swap gear — RunePilot will pause cleanly and notify you before continuing.",
        ),
        tip="You can save and reload your queue, and start the entire queue straight from the Dashboard or Training Queue page.",
        target_page="queue",
        target_page_label="Open Training Queue",
    ),
    TutorialStep(
        badge="STEP 6 OF 7  •  SAFETY & HOTKEYS",
        title="Stay Protected with Guardrails & Hotkeys",
        summary=(
            "RunePilot is built to fail safely instead of clicking blindly when something unexpected happens."
        ),
        bullets=(
            "Default Hotkeys: F6 = Start, F7 = Pause / Resume, F8 = Stop, F9 = Instant Emergency Stop (customizable in Settings).",
            "Automatic Safety Stops: pauses if the game window loses focus or closes, if template confidence drops, if health falls below your threshold, or if an unexpected screen/death appears.",
            "Activity Logs record every action, safety pause, and confidence score so you can review or export a session log anytime.",
        ),
        tip="Always test a new calibration in Test Mode first and watch Activity Logs to confirm detections look accurate.",
        target_page="settings",
        target_page_label="Open Settings & Hotkeys",
    ),
    TutorialStep(
        badge="STEP 7 OF 7  •  UPDATES & QUICK START",
        title="Automatic In-App Updates — You're Ready!",
        summary=(
            "RunePilot checks GitHub Releases for new versions and applies incremental updates "
            "automatically while keeping all your server profiles and settings intact."
        ),
        bullets=(
            "Visit the Updates tab anytime to check for releases, view release notes, and install with one click (blocked safely while training is active).",
            "Quick-start checklist: 1) Pick or create a Server Profile  →  2) Calibrate with 'Select on Screen'  →  3) Test in Test Mode  →  4) Start Training.",
            "You can reopen this tutorial anytime from the 'Tutorial' button in the top bar or from Settings.",
        ),
        tip="Click 'Finish & Start' below to jump in — happy training!",
        target_page="updates",
        target_page_label="Open Updates",
    ),
)


class TutorialDialog(QDialog):
    """Step-by-step interactive walkthrough with a prominent Skip button."""

    def __init__(
        self,
        navigate_cb: Callable[[str], None] | None = None,
        dont_show_default: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._navigate_cb = navigate_cb
        self._step_index = 0
        self.skipped = False
        self.completed = False

        self.setWindowTitle("RunePilot – Interactive Tutorial")
        self.resize(740, 540)
        self.setMinimumSize(640, 480)
        self.setStyleSheet(STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        # Progress bar + top header row
        top_row = QHBoxLayout()
        self.badge_label = QLabel("")
        self.badge_label.setStyleSheet(
            f"color: {PALETTE['purple_secondary']}; font-size: 11px; font-weight: 700; letter-spacing: 0.8px;"
        )
        top_row.addWidget(self.badge_label)
        top_row.addStretch()

        self.skip_top_btn = QPushButton("Skip Tutorial")
        self.skip_top_btn.setToolTip("Already know how RunePilot works? Skip the walkthrough.")
        self.skip_top_btn.clicked.connect(self._on_skip)
        top_row.addWidget(self.skip_top_btn)
        layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(1, len(TUTORIAL_STEPS))
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        layout.addWidget(self.progress_bar)

        # Main content card
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(12)

        self.title_label = QLabel("")
        self.title_label.setObjectName("PageTitle")
        self.title_label.setWordWrap(True)
        card_layout.addWidget(self.title_label)

        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet(
            f"color: {PALETTE['text_secondary']}; font-size: 13px; background: transparent;"
        )
        card_layout.addWidget(self.summary_label)

        self.bullets_label = QLabel("")
        self.bullets_label.setWordWrap(True)
        self.bullets_label.setTextFormat(Qt.TextFormat.RichText)
        self.bullets_label.setStyleSheet(
            f"color: {PALETTE['text_primary']}; font-size: 13px; line-height: 1.5; background: transparent;"
        )
        card_layout.addWidget(self.bullets_label)

        card_layout.addStretch()

        # Tip callout box
        tip_frame = QFrame()
        tip_frame.setStyleSheet(
            f"background-color: {PALETTE['bg_main']}; border: 1px solid {PALETTE['purple_primary']}; "
            "border-radius: 8px; padding: 8px 12px;"
        )
        tip_layout = QHBoxLayout(tip_frame)
        tip_layout.setContentsMargins(6, 4, 6, 4)
        self.tip_label = QLabel("")
        self.tip_label.setWordWrap(True)
        self.tip_label.setStyleSheet(
            f"color: {PALETTE['text_primary']}; font-size: 12px; background: transparent; border: none;"
        )
        tip_layout.addWidget(self.tip_label, stretch=1)

        self.jump_btn = QPushButton("Open Page")
        self.jump_btn.clicked.connect(self._on_jump_to_page)
        tip_layout.addWidget(self.jump_btn)
        card_layout.addWidget(tip_frame)

        layout.addWidget(card, stretch=1)

        # Footer controls
        footer = QHBoxLayout()
        self.dont_show_cb = QCheckBox("Don't show automatically on startup")
        self.dont_show_cb.setChecked(dont_show_default)
        footer.addWidget(self.dont_show_cb)
        footer.addStretch()

        self.back_btn = QPushButton("Back")
        self.back_btn.clicked.connect(self._on_back)
        self.next_btn = QPushButton("Next")
        self.next_btn.setObjectName("PrimaryButton")
        self.next_btn.clicked.connect(self._on_next)

        footer.addWidget(self.back_btn)
        footer.addWidget(self.next_btn)
        layout.addLayout(footer)

        self._render_step()

    @property
    def step_index(self) -> int:
        return self._step_index

    @property
    def should_suppress_startup(self) -> bool:
        return self.dont_show_cb.isChecked()

    def _render_step(self) -> None:
        step = TUTORIAL_STEPS[self._step_index]
        self.badge_label.setText(step.badge)
        self.progress_bar.setValue(self._step_index + 1)
        self.title_label.setText(step.title)
        self.summary_label.setText(step.summary)

        bullet_html = "".join(
            f"<p style='margin: 6px 0;'>• &nbsp;{b}</p>" for b in step.bullets
        )
        self.bullets_label.setText(bullet_html)
        self.tip_label.setText(f"<b>Tip:</b> {step.tip}")
        self.jump_btn.setText(step.target_page_label)
        self.jump_btn.setVisible(self._navigate_cb is not None)

        self.back_btn.setEnabled(self._step_index > 0)
        is_last = self._step_index == len(TUTORIAL_STEPS) - 1
        if is_last:
            self.next_btn.setText("Finish & Start")
            self.next_btn.setObjectName("SuccessButton")
        else:
            self.next_btn.setText("Next")
            self.next_btn.setObjectName("PrimaryButton")
        self.next_btn.style().unpolish(self.next_btn)
        self.next_btn.style().polish(self.next_btn)

    def _on_jump_to_page(self) -> None:
        if self._navigate_cb is not None:
            step = TUTORIAL_STEPS[self._step_index]
            self._navigate_cb(step.target_page)

    def _on_back(self) -> None:
        if self._step_index > 0:
            self._step_index -= 1
            self._render_step()

    def _on_next(self) -> None:
        if self._step_index < len(TUTORIAL_STEPS) - 1:
            self._step_index += 1
            self._render_step()
            if self._navigate_cb is not None:
                self._navigate_cb(TUTORIAL_STEPS[self._step_index].target_page)
        else:
            self.completed = True
            self.accept()

    def _on_skip(self) -> None:
        self.skipped = True
        self.dont_show_cb.setChecked(True)
        self.reject()
