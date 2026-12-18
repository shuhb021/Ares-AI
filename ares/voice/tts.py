"""Text-to-Speech using Piper TTS with asynchronous pipelined playback."""

from pathlib import Path
from queue import Queue
import threading
import time
import wave
import numpy as np
import sounddevice as sd
from huggingface_hub import hf_hub_download
from piper import PiperVoice

from ares import config
from ares.voice.audio import play_audio


def resolve_piper_voice(voice_name: str, models_dir: Path | str | None = None) -> tuple[Path, Path]:
    """Ensure voice model (.onnx and .onnx.json) is downloaded and return file paths."""
    dest_dir = Path(models_dir or config.PIPER_DIR)
    dest_dir.mkdir(parents=True, exist_ok=True)

    onnx_path = dest_dir / f"{voice_name}.onnx"
    json_path = dest_dir / f"{voice_name}.onnx.json"

    if onnx_path.exists() and json_path.exists():
        return onnx_path, json_path

    # Try resolving from Hugging Face rhasspy/piper-voices
    # Format e.g.: en_US-lessac-medium -> en/en_US/lessac/medium/en_US-lessac-medium.onnx
    parts = voice_name.split("-")
    if len(parts) >= 3:
        locale = parts[0]
        speaker = parts[1]
        quality = parts[2]
        lang = locale.split("_")[0]
        rel_base = f"{lang}/{locale}/{speaker}/{quality}/{voice_name}"
    else:
        rel_base = voice_name

    for ext, target in [(".onnx", onnx_path), (".onnx.json", json_path)]:
        if not target.exists():
            print(f"Downloading Piper voice '{voice_name}{ext}'...")
            downloaded = hf_hub_download(
                repo_id="rhasspy/piper-voices",
                filename=f"{rel_base}{ext}",
            )
            Path(downloaded).replace(target)

    return onnx_path, json_path


class PiperTTS:
    """Piper Text-to-Speech engine."""

    def __init__(
        self,
        voice_name: str | None = None,
        models_dir: Path | str | None = None,
        use_cuda: bool = False,
    ):
        self.voice_name = voice_name or config.PIPER_VOICE
        self.models_dir = Path(models_dir or config.PIPER_DIR)
        self.use_cuda = use_cuda
        self._voice = None

    @property
    def voice(self) -> PiperVoice:
        if self._voice is None:
            onnx_path, json_path = resolve_piper_voice(self.voice_name, self.models_dir)
            self._voice = PiperVoice.load(
                model_path=str(onnx_path),
                config_path=str(json_path),
                use_cuda=self.use_cuda,
            )
        return self._voice

    @property
    def sample_rate(self) -> int:
        return self.voice.config.sample_rate

    def synthesize(self, text: str) -> np.ndarray:
        """Synthesize text and return mono float32 waveform numpy array."""
        text = text.strip()
        if not text:
            return np.zeros(0, dtype=np.float32)

        arrays = []
        for chunk in self.voice.synthesize(text):
            if chunk.audio_int16_array is not None and len(chunk.audio_int16_array) > 0:
                arrays.append(chunk.audio_int16_array)

        if not arrays:
            return np.zeros(0, dtype=np.float32)

        full_int16 = np.concatenate(arrays)
        return full_int16.astype(np.float32) / 32768.0

    def synthesize_to_file(self, text: str, output_path: str | Path) -> Path:
        """Synthesize text directly to a WAV file."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "wb") as wf:
            self.voice.synthesize_wav(text, wf)
        return out

    def speak(self, text: str, blocking: bool = True):
        """Synthesize text and play through default audio output."""
        audio = self.synthesize(text)
        if len(audio) > 0:
            play_audio(audio, sample_rate=self.sample_rate, blocking=blocking)

    def create_player(self) -> "AsyncTTSPlayer":
        """Create an asynchronous background player for pipelined voice output."""
        return AsyncTTSPlayer(self)


class AsyncTTSPlayer:
    """Asynchronous pipelined TTS player that synthesizes and plays audio continuously without blocking LLM generation."""

    def __init__(self, tts: PiperTTS):
        self.tts = tts
        self._queue = Queue()
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def feed(self, sentence: str):
        """Queue a sentence for background synthesis and sequential playback."""
        clean = sentence.strip()
        if clean and not self._stop_event.is_set():
            self._queue.put(clean)

    def _worker(self):
        while not self._stop_event.is_set():
            try:
                sentence = self._queue.get(timeout=0.1)
            except Exception:
                continue

            try:
                if self._stop_event.is_set():
                    break
                audio = self.tts.synthesize(sentence)
                if len(audio) > 0 and not self._stop_event.is_set():
                    play_audio(audio, sample_rate=self.tts.sample_rate, blocking=True)
            except Exception:
                pass
            finally:
                self._queue.task_done()

    def wait_until_done(self):
        """Block until all queued sentences have finished playing."""
        while not self._queue.empty():
            if self._stop_event.is_set():
                return
            time.sleep(0.05)
        self._queue.join()

    def stop(self):
        """Discard pending audio and stop worker immediately."""
        self._stop_event.set()
        try:
            sd.stop()
        except Exception:
            pass
        with self._queue.mutex:
            self._queue.queue.clear()
