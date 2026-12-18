import os
from pathlib import Path

from ares import PROJECT_ROOT

MODELS_DIR = Path(os.environ["HF_HOME"])
WHISPER_DIR = Path(os.getenv("ARES_WHISPER_DIR", MODELS_DIR / "whisper"))
PIPER_DIR = Path(os.getenv("ARES_PIPER_DIR", MODELS_DIR / "piper"))

BASE_MODEL = os.getenv("ARES_BASE_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
WHISPER_MODEL = os.getenv("ARES_WHISPER_MODEL", "small.en")
PIPER_VOICE = os.getenv("ARES_PIPER_VOICE", "en_US-lessac-medium")
DEVICE = os.getenv("ARES_DEVICE", "cuda")
VOICE_DEVICE = os.getenv("ARES_VOICE_DEVICE", "cpu")

# "4bit" mode for minimal VRAM (~1.2GB); "bf16" for native uncompressed GPU inference (~3.1GB)
LOAD_MODE = os.getenv("ARES_LOAD_MODE", "bf16")

MAX_NEW_TOKENS = int(os.getenv("ARES_MAX_NEW_TOKENS", "1024"))
VOICE_MAX_NEW_TOKENS = int(os.getenv("ARES_VOICE_MAX_NEW_TOKENS", "220"))
FULL_HAND = os.getenv("ARES_FULL_HAND", "1").lower() in ("1", "true", "yes", "on")
TEMPERATURE = float(os.getenv("ARES_TEMPERATURE", "0.7"))
TOP_P = float(os.getenv("ARES_TOP_P", "0.9"))
DEFAULT_SYSTEM_PROMPT = os.getenv(
    "ARES_SYSTEM_PROMPT",
    "You are Ares, a helpful and knowledgeable AI assistant running locally on this machine. Your name is Ares.",
)
VOICE_SYSTEM_PROMPT = os.getenv(
    "ARES_VOICE_SYSTEM_PROMPT",
    "You are Ares, a helpful AI assistant. Speak naturally, concisely, and directly for voice conversation.",
)

for _d in (MODELS_DIR, WHISPER_DIR, PIPER_DIR):
    _d.mkdir(parents=True, exist_ok=True)
