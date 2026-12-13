"""RunePilot desktop application entry point."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from runepilot.assets import ensure_brand_assets
from runepilot.ui.main_window import RunePilotMainWindow
from runepilot.version import APP_NAME


def main() -> int:
    ensure_brand_assets()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = RunePilotMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
