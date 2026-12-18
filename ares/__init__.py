import os
import sys
from pathlib import Path

from dotenv import load_dotenv

__version__ = "0.1.0"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Ensure virtualenv Scripts and bundled ffmpeg are in PATH for Whisper and audio tooling
_scripts_dir = str(Path(sys.executable).parent)
if _scripts_dir not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _scripts_dir + os.pathsep + os.environ.get("PATH", "")

# transformers/huggingface_hub read HF_HOME at import time, so this has to happen
# before any of them are imported anywhere in the package.
os.environ.setdefault(
    "HF_HOME", os.getenv("ARES_MODELS_DIR") or str(PROJECT_ROOT / "models")
)
