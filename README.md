# PilotCore

**PilotCore** is a unified Windows desktop launcher combining **RustPilot** and **RunePilot** in one clean, dark-obsidian application with single-window switching and automatic in-app updates.

---

## Included Apps

### RustPilot
- Automatically downloads and launches the latest native `RustPilot.exe` from [`paintballsavage12/Rust-TC-Studio`](https://github.com/paintballsavage12/Rust-TC-Studio/releases).
- Stays alive in the background when you switch views so swapping back is instant.

### RunePilot
- All-in-one RuneScape Classic training client for private servers that permit automation.
- Supports all **18 RSC skills** (Combat, Gathering, Production, Other Skills) with reusable training profiles and a multi-skill **Training Queue**.
- **Universal Server Calibration Wizard** with one-click **Select on Screen** region drag pickers, **Pick Point** crosshairs, template capture, and read-only recognition accuracy testing.
- **Built-in Simulated RSC Environment** & **Recognition-Only Test Mode** for safe offline testing.
- **Safety Guardrails & Hotkeys** (`F6` Start, `F7` Pause/Resume, `F8` Stop, `F9` Emergency Stop) with window focus locking, health checks, and full activity logs.
- **7-Step Interactive Tutorial** with a one-click **Skip Tutorial** option.

---

## Single-Window Switching
- Launching **PilotCore** opens the unified main menu with **RustPilot** and **RunePilot** cards.
- Only **one window and one taskbar tab** stay visible at a time across PilotCore, RustPilot, and RunePilot.
- A compact, draggable **Quick Switcher** bar (`PilotCore | RustPilot | RunePilot`) lets you swap between apps in one click without closing anything.

---

## Installation & Updates (Windows 10 / 11 64-bit)

1. Download the latest Windows installer from the [**Releases**](https://github.com/paintballsavage12/PilotCore/releases/latest) page.
2. Run the installer — no Python or extra runtimes required, and no admin privileges needed.
3. All future updates install directly inside PilotCore (**Check for updates → Download & Install Update**) with SHA-256 verification, automatic rollback on failure, and automatic relaunch while preserving all user profiles and settings.

---

## Development & Testing

```bash
pip install -r requirements-dev.txt
pytest -v
python main.py
```
