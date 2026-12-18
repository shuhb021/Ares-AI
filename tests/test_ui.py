"""Test suite for Ares PyQt6 User Interface."""

import sys
import os
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap

# Ensure project root in sys.path
root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from UI.ares_ui import AresWindow, Orb, FloatingOrb, build_orb, CLEAN, SRC


def test_orb_build():
    build_orb()
    assert os.path.exists(CLEAN) or os.path.exists(SRC)


def test_orb_widgets(app):
    pix_path = CLEAN if os.path.exists(CLEAN) else SRC
    pix = QPixmap(str(pix_path))
    assert not pix.isNull()

    orb = Orb(pix, size=180)
    assert orb.width() == 180
    assert orb.height() == 180

    # Test state transitions
    orb.set_state("thinking")
    assert orb.target > 2.0
    orb.set_state("listening")
    assert orb.target > 1.5
    orb.set_state("ready")
    assert orb.target == 1.0

    floating = FloatingOrb(pix)
    assert floating.width() == 150
    floating.close()


def test_ares_window_lifecycle(app):
    pix_path = CLEAN if os.path.exists(CLEAN) else SRC
    pix = QPixmap(str(pix_path))

    win = AresWindow(pix, is_test=True)
    assert win.windowTitle() == "Ares AI Desktop Agent"
    assert win.chat is not None
    assert win.input is not None

    # Test to_orb and restore transitions
    win.to_orb()
    assert win.isHidden()

    win.restore()
    assert win.isVisible()

    # Test toggle functions
    initial_tts = win.voice_replies_enabled
    win.toggle_tts()
    assert win.voice_replies_enabled != initial_tts
    win.toggle_tts()

    initial_wake = win.wake_word_enabled
    win.toggle_wake()
    assert win.wake_word_enabled != initial_wake
    win.toggle_wake()

    initial_fh = win.full_hand_enabled
    win.toggle_full_hand()
    assert win.full_hand_enabled != initial_fh
    win.toggle_full_hand()

    win.on_step_progress("[Thought] Checking web sources")
    assert "Checking web sources" in win.chat.toPlainText()

    win.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    test_orb_build()
    test_orb_widgets(app)
    test_ares_window_lifecycle(app)
    print("All UI tests passed successfully!")
