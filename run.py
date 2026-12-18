"""Root entrypoint to run Ares: python run.py"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ares.cli import main

KNOWN_COMMANDS = {"download", "info", "chat", "ui", "task", "wakeup", "voice", "speak", "transcribe"}

if __name__ == "__main__":
    # If run with no arguments, launch the graphical UI by default
    if len(sys.argv) == 1:
        sys.argv.append("ui")
    elif len(sys.argv) > 1:
        first_arg = sys.argv[1].lower()
        if first_arg in ("--wakeup", "-w"):
            sys.argv[1] = "voice"
        elif first_arg in ("--ui", "gui", "-ui"):
            sys.argv[1] = "ui"
        elif first_arg == "--test":
            sys.argv[1] = "ui"
            sys.argv.insert(2, "--test")

    try:
        main()
    except (KeyboardInterrupt, EOFError):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        sys.exit(0)
