"""Fast, high-accuracy Speech-to-Text using OpenAI Whisper."""

from pathlib import Path
from typing import Union
import numpy as np
import torch

from ares import config
from ares.voice.audio import record_push_to_talk, record_with_vad

_whisper_mod = None

def _get_whisper():
    global _whisper_mod
    if _whisper_mod is None:
        import whisper
        _whisper_mod = whisper
    return _whisper_mod


class WhisperSTT:
    """Whisper Speech-to-Text engine optimized for low-latency conversational audio."""

    def __init__(
        self,
        model_name: str | None = None,
        device: str | None = None,
        download_root: Path | str | None = None,
    ):
        self.model_name = model_name or config.WHISPER_MODEL
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.download_root = str(download_root or config.WHISPER_DIR)
        self._model = None

    @property
    def model(self):
        if self._model is None:
            w = _get_whisper()
            self._model = w.load_model(
                self.model_name,
                device=self.device,
                download_root=self.download_root,
            )
        return self._model

    def warmup(self):
        """Pre-warm Whisper on device to eliminate first-turn CUDA kernel compilation delay."""
        try:
            w = _get_whisper()
            m = self.model
            dummy = np.zeros(w.audio.SAMPLE_RATE, dtype=np.float32)
            padded = w.pad_or_trim(dummy)
            mel = w.log_mel_spectrogram(padded, n_mels=m.dims.n_mels).to(self.device)
            opts = w.DecodingOptions(language="en", fp16=(self.device == "cuda"))
            _ = w.decode(m, mel, opts)
        except Exception:
            pass

    def transcribe(
        self,
        audio_input: Union[str, Path, np.ndarray],
        fp16: bool | None = None,
        language: str = "en",
        initial_prompt: str = "Ares is a helpful AI assistant running locally on this machine.",
        **kwargs,
    ) -> str:
        """Transcribe audio from a file path or numpy array (16kHz float32 mono).

        Uses direct single-pass decoding for conversational utterances (<= 30s) to achieve
        sub-second latency without multi-pass temperature fallback overhead.
        """
        w = _get_whisper()
        if isinstance(audio_input, (str, Path)):
            audio_source = w.load_audio(str(audio_input))
        elif isinstance(audio_input, np.ndarray):
            audio_source = audio_input.astype(np.float32)
        else:
            raise ValueError(f"Unsupported audio input type: {type(audio_input)}")

        if len(audio_source) == 0:
            return ""

        use_fp16 = fp16 if fp16 is not None else (self.device == "cuda")

        # Fast path for conversational clips under 30 seconds (~0.5 - 0.8s on GPU)
        max_samples = 30 * w.audio.SAMPLE_RATE
        if len(audio_source) <= max_samples:
            padded = w.pad_or_trim(audio_source)
            mel = w.log_mel_spectrogram(padded, n_mels=self.model.dims.n_mels).to(self.device)
            options = w.DecodingOptions(
                language=language,
                fp16=use_fp16,
                prompt=initial_prompt,
                temperature=0.0,
                beam_size=1,
            )
            result = w.decode(self.model, mel, options)
            return result.text.strip()

        # Multi-window path for long audio recordings
        result = self.model.transcribe(
            audio_source,
            fp16=use_fp16,
            language=language,
            initial_prompt=initial_prompt,
            temperature=0.0,
            beam_size=1,
            best_of=1,
            condition_on_previous_text=False,
            **kwargs,
        )
        return result.get("text", "").strip()

    def listen_and_transcribe(
        self,
        push_to_talk: bool = True,
        **kwargs,
    ) -> str:
        """Record from microphone and transcribe to text."""
        if push_to_talk:
            audio = record_push_to_talk()
        else:
            stop_ev = kwargs.pop("stop_event", None)
            audio = record_with_vad(stop_event=stop_ev)

        if len(audio) == 0:
            return ""

        return self.transcribe(audio, **kwargs)
