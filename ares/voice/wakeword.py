"""Autonomous Wake Word Detection for Ares AI ("Hey Ares!")."""

import re
import time
from typing import Optional, Tuple
import numpy as np
import sounddevice as sd

from ares.voice.audio import play_audio
from ares.voice.stt import WhisperSTT


# Regex patterns matching wake word variations and capturing trailing command
WAKE_PATTERNS = [
    re.compile(r"^\s*(?:hey|hi|ok|hello)[,\s]+(?:ares|aris|iris|ayres|eris)\b[,.!\s]*(.*)$", re.IGNORECASE),
    re.compile(r"^\s*(?:ares|aris|iris|ayres|eris)\b[,.!\s]*(.*)$", re.IGNORECASE),
    re.compile(r"\b(?:hey|hi)[,\s]+(?:ares|aris|iris|ayres|eris)\b[,.!\s]*(.*)$", re.IGNORECASE),
]


def generate_wake_chime(sample_rate: int = 22050) -> np.ndarray:
    """Generate a high-tech two-tone pleasant wake sound (D5 587Hz -> A5 880Hz)."""
    t1 = np.linspace(0, 0.08, int(sample_rate * 0.08), False)
    t2 = np.linspace(0, 0.12, int(sample_rate * 0.12), False)
    tone1 = 0.25 * np.sin(2 * np.pi * 587.33 * t1) * np.hanning(len(t1))
    tone2 = 0.35 * np.sin(2 * np.pi * 880.0 * t2) * np.hanning(len(t2))
    return np.concatenate([tone1, tone2]).astype(np.float32)


def play_wake_chime():
    """Play the wake sound effect."""
    chime = generate_wake_chime()
    try:
        play_audio(chime, sample_rate=22050, blocking=True)
    except Exception:
        pass


def extract_wake_command(text: str) -> Tuple[bool, str]:
    """Check if text contains the wake phrase and extract any trailing command."""
    clean = text.strip()
    for pat in WAKE_PATTERNS:
        m = pat.search(clean)
        if m:
            cmd = m.group(1).strip().strip(".,!?")
            return True, cmd
    return False, ""


class WakeWordDetector:
    """Continuous low-power wake word listener with dynamic noise calibration."""

    def __init__(
        self,
        stt: WhisperSTT,
        sample_rate: int = 16000,
        chunk_size: int = 1024,
        silence_timeout: float = 0.8,
        max_record_time: float = 6.0,
    ):
        self.stt = stt
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.silence_timeout = silence_timeout
        self.max_record_time = max_record_time

    def listen_for_wake(self) -> Tuple[bool, str, str]:
        """Listen until speech is heard and evaluate for wake word.

        Returns:
            (is_wake_word, full_transcription, extracted_command)
        """
        chunks = []
        stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.chunk_size,
        )

        try:
            with stream:
                # 1. Quick ambient calibration (150ms)
                ambient = []
                for _ in range(int(0.15 * self.sample_rate / self.chunk_size)):
                    data, _ = stream.read(self.chunk_size)
                    ambient.append(np.sqrt(np.mean(data.flatten() ** 2)))

                baseline = float(np.mean(ambient)) if ambient else 0.005
                threshold = max(0.012, min(0.06, baseline * 2.5))

                has_speech_started = False
                silence_start = None
                start_time = time.time()

                while True:
                    data, _ = stream.read(self.chunk_size)
                    flat = data.flatten()
                    energy = np.sqrt(np.mean(flat ** 2))

                    if energy > threshold:
                        has_speech_started = True
                        silence_start = None
                        chunks.append(flat)
                    elif has_speech_started:
                        chunks.append(flat)
                        if silence_start is None:
                            silence_start = time.time()
                        elif time.time() - silence_start >= self.silence_timeout:
                            break

                    # Guard against runaway recording
                    if time.time() - start_time >= self.max_record_time:
                        break

        except (KeyboardInterrupt, SystemExit):
            try:
                sd.stop()
            except Exception:
                pass
            raise

        if not chunks or not has_speech_started:
            return False, "", ""

        audio_data = np.concatenate(chunks, axis=0).flatten()

        # Minimum audio length: 0.35s to filter random clicks
        if len(audio_data) < int(0.35 * self.sample_rate):
            return False, "", ""

        # Transcribe with Whisper
        text = self.stt.transcribe(audio_data).strip()
        if not text:
            return False, "", ""

        matched, cmd = extract_wake_command(text)
        return matched, text, cmd

