"""Ares AI Desktop Agent - UI Application Wrapper."""

import sys
import os
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap

from UI.ares_ui import AresWindow, build_orb, CLEAN, SRC


def run_ui(is_test: bool = False):
    """Launch the Ares AI PyQt6 desktop interface."""
    build_orb()
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)

    pix_path = CLEAN if os.path.exists(CLEAN) else SRC
    pix = QPixmap(str(pix_path))
    win = AresWindow(pix, is_test=is_test)
    win.show()

    if is_test:
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(400, lambda: win.execute_user_command("Test desktop"))
        QTimer.singleShot(900, lambda: win.to_orb())
        QTimer.singleShot(1400, lambda: (win.restore(), app.quit()))

    return app.exec()


if __name__ == "__main__":
    is_t = "--test" in sys.argv
    sys.exit(run_ui(is_test=is_t))

