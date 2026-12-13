# RunePilot – All-in-One RuneScape Classic Training Client

RunePilot is a modular, standalone Windows desktop application built with **Python**, **PySide6**, and **OpenCV** for RuneScape Classic-style private servers that explicitly permit automation.

- **One-Download Windows Installer (`RunePilotSetup.exe`)** — bundles the Python runtime, PySide6, OpenCV, `RunePilot.exe`, and `RunePilotUpdater.exe`. No Python, Git, Node.js, or terminal commands required for end users.
- **No login, no subscriptions, no authentication codes, and no Replit dependency** after installation.
- **Professional Black & Purple Gaming Utility UI** with 11 navigation tabs and real-time honest telemetry (unavailable metrics are clearly marked instead of fabricated).
- **All 18 Standard RuneScape Classic Skills** organized as independent modules:
  - **Combat:** Attack, Strength, Defence, Hits, Ranged, Prayer, Magic
  - **Gathering:** Mining, Fishing, Woodcutting
  - **Production:** Smithing, Cooking, Crafting, Fletching, Herblaw, Firemaking
  - **Other:** Agility, Thieving
- **Universal Server Support & Calibration Wizard** — never hardcoded to a single private server; supports multiple server profiles with portable JSON import/export.
- **Built-In Simulated RSC Environment & Recognition-Only Test Mode** — test recognition accuracy, inventory, banking, combat food consumption, and safety stops offline before connecting to a live server.
- **Mandatory In-App GitHub Releases Updater** — checks for updates on launch or on demand, diffs installed file hashes against an authenticated version manifest, downloads only changed files (with automatic full-package recovery fallback), verifies SHA-256 checksums, backs up and rolls back automatically on failure, cleans obsolete files, preserves all user data, and relaunches automatically.

---

## Safety & Calibration Honesty

- RunePilot uses **standard OS screen capture and input methods only**. It does **not** inject code, read/modify game memory, bypass anti-cheat systems, or automate CAPTCHA/moderation challenges.
- **Server-specific calibration is required before live training.** Because RSC private servers vary in window resolution, client skins, and mechanics, all live server routines require running the **Calibration Wizard** (game window, inventory boundaries, health indicator, bank/skill regions, resource/NPC templates, and interaction spots) and verifying recognition in **Test Mode** first.
- **Built-in safety guardrails:**
  - Strict game-window boundary enforcement on all mouse actions.
  - Automatic pause when the selected game window becomes unavailable.
  - Automatic stop on unexpected interfaces, moderation challenges, low recognition confidence, depleted supplies, or detected character death.
  - Single-routine lock (prevents multiple training routines from running simultaneously).
  - Active-training update lock (never installs updates while a routine is running).
  - Global/app customizable hotkeys: `F6` Start, `F7` Pause/Resume, `F8` Stop, `F9` Emergency Stop.

---

## End-User Installation (Windows 10 / 11 64-bit)

1. Download **`RunePilotSetup.exe`** from the GitHub Releases page.
2. Run **`RunePilotSetup.exe`** (no administrator privileges required; installs to `%LOCALAPPDATA%\Programs\RunePilot`).
3. Launch **RunePilot** from the Desktop or Start Menu shortcut.
4. Open **Server Profiles** and **Calibration** (or enable **Simulated RSC Environment** on the Dashboard to test offline).
5. Configure your skill or **Training Queue** and start in **Test Mode** to verify recognition before enabling live input.

All future updates are delivered directly inside **RunePilot → Updates** with zero manual reinstallations.

---

## User Data & File Separation

Installation files and user data are strictly separated so updates and reinstalls preserve all user configurations:

- **Installation directory:** `%LOCALAPPDATA%\Programs\RunePilot` (`RunePilot.exe`, `RunePilotUpdater.exe`, bundled runtime)
- **User settings & profiles:** `%APPDATA%\RunePilot` (`settings.json`, `server_profiles/`, `training_profiles/`, `calibration_images/`)
- **Logs, backups & temp files:** `%LOCALAPPDATA%\RunePilot` (`logs/`, `updates/`, `backups/`, `temp/`)

---

## Building `RunePilotSetup.exe` Locally on Windows

Prerequisites for developers building from source on Windows 10/11 64-bit:
- Python 3.12+
- [Inno Setup 6](https://jrsoftware.org/isinfo.php)

```powershell
pip install -r requirements-dev.txt
.\packaging\build_windows.ps1 -Version 1.0.0 -GitHubRepo owner/repo -Channel stable
```

Outputs are generated in `dist\release\`:
- `RunePilotSetup.exe` — single downloadable Windows installer
- `RunePilot-full-recovery-v1.0.0.zip` — full recovery package
- `release-manifest.json` — authenticated version & incremental file manifest
- `SHA256SUMS.txt` — SHA-256 integrity checksums

---

## Automated GitHub Releases Pipeline

`.github/workflows/windows-release.yml` runs on `windows-latest` whenever a version tag (`v*.*.*`) is pushed or manually dispatched:

1. Installs Python 3.12 and `requirements-dev.txt`.
2. Generates the RunePilot `.ico` and `.png` brand assets.
3. Runs the full `pytest` automated test suite (blocks release if any test fails).
4. Builds `RunePilot.exe` and `RunePilotUpdater.exe` with PyInstaller.
5. Compiles `RunePilotSetup.exe` with Inno Setup 6.
6. Generates `release-manifest.json`, `RunePilot-full-recovery-*.zip`, and `SHA256SUMS.txt`.
7. Publishes all assets to GitHub Releases.

To trigger a release:
```bash
git tag v1.0.0
git push origin v1.0.0
```

---

## Running Automated Tests

```bash
QT_QPA_PLATFORM=offscreen pytest -v
```
