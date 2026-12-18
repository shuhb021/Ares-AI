"""Voice I/O for Ares: Whisper Speech-to-Text, Piper TTS, and Wake-word detection."""

from ares.voice.audio import play_audio, record_audio, record_push_to_talk, record_with_vad
from ares.voice.pipeline import VoiceAssistant
from ares.voice.stt import WhisperSTT
from ares.voice.tts import PiperTTS
from ares.voice.wakeword import WakeWordDetector, extract_wake_command, play_wake_chime

__all__ = [
    "WhisperSTT",
    "PiperTTS",
    "VoiceAssistant",
    "WakeWordDetector",
    "play_audio",
    "record_audio",
    "record_push_to_talk",
    "record_with_vad",
    "play_wake_chime",
    "extract_wake_command",
]
