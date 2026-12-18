# Ares AI

A fast, lightweight, and fully local Windows Desktop AI Agent powered by **Qwen 2.5 (1.5B)**, **OpenAI Whisper**, and **Piper TTS** with **Ares Hands** system control and **Auto-Wakeup ("Hey Ares!")**.

## Architecture & Hardware Constraints

- **Hardware:** RTX 5050 Laptop (8GB VRAM, Blackwell `sm_120`), 24GB System RAM.
- **PyTorch:** Must use PyTorch with `cu128` wheels (`torch==2.11.0+cu128`) for RTX 50-series compatibility.
- **VRAM Containment:**
  - LLM (`Qwen/Qwen2.5-1.5B-Instruct`) runs in native `bfloat16` on `cuda`, consuming strictly **~3.1 GB VRAM**.
  - Whisper STT (`small.en`) runs on `cpu` (`ARES_VOICE_DEVICE=cpu`) to guarantee no VRAM spikes on 8GB GPUs.
  - Piper TTS runs on CPU ONNX runtime.
- **Auto-Wakeup:**
  - `ares/voice/wakeword.py`: Continuous low-power listening for `"Hey Ares!"` with dynamic ambient calibration and synthetic 2-tone wake chime.
  - Supports single-utterance commands: e.g. *"Hey Ares, open Chrome"* extracts `"open Chrome"` and executes immediately.
- **Ares Hands (System Interaction):**
  - Tool Registry: `ares/hands/tools.py` provides 15+ typed desktop automation tools.
  - Security Controller: `ares/hands/security.py` enforces 3-tier permissions, command allowlisting, path protection, and append-only audit logging to `logs/ares_audit.log`.
  - Multi-step Agent Engine: `ares/hands/agent.py` coordinates Qwen function calling with autonomous step execution.

## Key Workflows

- Run Auto-Wakeup ("Hey Ares!"): `wakeup.bat` or `run wakeup`
- Run Push-to-Talk Voice: `run` (or double-click `run.bat`)
- Run with VAD: `run voice --vad`
- Text Chat with Hands: `run chat`
- One-Shot Task: `run task "<instruction>"`
- Hardware Info: `run info`
- Run Test Suites:
  - `venv\Scripts\python.exe -m unittest tests/test_hands.py`
  - `venv\Scripts\python.exe -m unittest tests/test_wakeword.py`
