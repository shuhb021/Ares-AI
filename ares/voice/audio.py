"""Audio recording, playback, and device utilities."""

import threading
import time
import numpy as np
import sounddevice as sd


def play_audio(audio: np.ndarray, sample_rate: int = 22050, blocking: bool = True):
    """Play audio numpy array through the default output device."""
    if audio.dtype != np.float32 and audio.dtype != np.int16:
        audio = audio.astype(np.float32)
    sd.play(audio, samplerate=sample_rate)
    if blocking:
        try:
            sd.wait()
        except (KeyboardInterrupt, SystemExit):
            sd.stop()
            raise


def record_audio(duration: float, sample_rate: int = 16000) -> np.ndarray:
    """Record audio for a fixed duration in seconds."""
    frames = int(duration * sample_rate)
    recording = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="float32")
    try:
        sd.wait()
    except (KeyboardInterrupt, SystemExit):
        sd.stop()
        raise
    return recording.flatten()


def record_push_to_talk(sample_rate: int = 16000) -> np.ndarray:
    """Record user speech: press ENTER to talk, press ENTER when finished."""
    input("\n[Press ENTER to talk, or Ctrl+C to exit] ")

    chunks = []
    stop_event = threading.Event()

    def callback(indata, frames, time_info, status):
        if not stop_event.is_set():
            chunks.append(indata.copy())

    stream = sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", callback=callback)
    try:
        with stream:
            input("  [Listening... Press ENTER to send, or Ctrl+C to exit] ")
    except (KeyboardInterrupt, SystemExit):
        sd.stop()
        raise
    finally:
        stop_event.set()

    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks, axis=0).flatten()


def record_with_vad(
    sample_rate: int = 16000,
    silence_duration: float = 1.0,
    max_duration: float = 20.0,
    chunk_size: int = 1024,
    stop_event: threading.Event | None = None,
) -> np.ndarray:
    """Record audio with automatic voice activity detection and ambient calibration."""
    chunks = []
    stream = sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", blocksize=chunk_size)

    try:
        with stream:
            # Ambient noise calibration (first 250ms)
            ambient_energies = []
            for _ in range(int(0.25 * sample_rate / chunk_size)):
                data, _ = stream.read(chunk_size)
                ambient_energies.append(np.sqrt(np.mean(data.flatten() ** 2)))

            baseline = float(np.mean(ambient_energies)) if ambient_energies else 0.005
            # Dynamic threshold above noise floor, clamped between 0.012 and 0.05
            threshold = max(0.012, min(0.05, baseline * 2.5))

            print(f"  [Listening... speak now (ambient: {baseline:.4f}, trigger: {threshold:.4f}, Ctrl+C to exit)]")
            has_speech_started = False
            silence_start = None
            start_time = time.time()

            while True:
                if stop_event is not None and stop_event.is_set():
                    break
                data, _ = stream.read(chunk_size)
                flat = data.flatten()
                chunks.append(flat)

                energy = np.sqrt(np.mean(flat**2))

                if energy > threshold:
                    has_speech_started = True
                    silence_start = None
                elif has_speech_started:
                    if silence_start is None:
                        silence_start = time.time()
                    elif time.time() - silence_start >= silence_duration:
                        break

                if time.time() - start_time >= max_duration:
                    break
    except (KeyboardInterrupt, SystemExit):
        sd.stop()
        raise

    if not chunks or not has_speech_started:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks, axis=0).flatten()
