# Ares AI — Autonomous Windows Desktop AI Agent

A fast, lightweight, and fully local Windows Desktop AI Agent with **System Control (Ares Hands)** and **Auto-Wakeup ("Hey Ares!")** powered by **Qwen 2.5 (1.5B)**, **OpenAI Whisper**, and **Piper TTS**.

Ares can sit quietly in the background on your laptop, wake up instantly when you say **"Hey Ares!"**, listen to your natural-language voice/text instructions, intelligently break down multi-step goals, and interact directly with Windows OS (opening apps, typing, clicking, file operations, hardware status, screenshots) while enforcing a strict 3-tier security controller and audit logger.

---

## Quick Start

### 1. Auto-Wakeup Mode (Say "Hey Ares!")
Simply double-click:
```bat
wakeup.bat
```
*(Or run `run wakeup` in your terminal)*

Ares sits in low-power standby mode listening for **"Hey Ares!"**.
- Say: *"Hey Ares, what is my battery and CPU status?"* &rarr; Ares wakes up with a chime, checks hardware, and speaks the answer!
- Say: *"Hey Ares!"* &rarr; Ares chimes, replies *"Yes? I'm listening."*, and waits for your instruction hands-free!

### 2. Manual & Push-to-Talk Mode
Double-click:
```bat
run.bat
```
- **Push-to-Talk Voice:** Press `<Enter>` to speak, press `<Enter>` to send.
- **Interactive Chat with Hands:** `run chat`
- **One-Shot Terminal Task:** `run task "Open notepad and check system status"`
- **Hands-Free VAD:** `run voice --vad`

---

## Wake-Word & Voice Intelligence

- **Wake Phrase:** `"Hey Ares!"` (also supports `"Ares"`, `"Hi Ares"`, `"Hello Ares"`).
- **Zero-Latency Instant Execution:** If you speak the command in the same breath (e.g. *"Hey Ares, open Chrome"*), Ares detects the wake phrase, extracts the command, and executes it immediately without asking you to repeat.
- **Standby & Chime Feedback:** Generates an instant high-tech two-tone synthetic audio chime (587Hz &rarr; 880Hz) to confirm wake-up.
- **Energy-Aware VAD:** Uses dynamic ambient calibration so microphone listening consumes ~0% CPU when the room is silent.

---

## System Interaction Capabilities (Ares Hands)

Ares is equipped with native Windows desktop tools:

- **Applications:** Launch apps by name/alias (`open_application`), terminate processes (`close_application`). Resolves apps dynamically via Windows Registry App Paths and ShellExecute without hardcoded paths.
- **Mouse & Keyboard:** Move cursor (`mouse_move`), click & double-click (`mouse_click`), scroll (`mouse_scroll`), type text with Unicode/clipboard support (`type_text`), and trigger shortcuts (`press_key`).
- **Screen & Windows:** Inspect active window title & geometry (`get_active_window`), list visible windows (`list_windows`), capture full screenshots (`take_screenshot`).
- **File Management:** List files (`list_files`), recursive search (`search_files`), read files (`read_file`), create files (`create_file`), edit/append (`edit_file`), move/rename (`move_file`), and delete (`delete_file`).
- **Hardware & System Monitoring:** CPU load, RAM usage, battery percent & charging status, GPU VRAM allocation, disk space (`get_system_status`), top running processes (`get_running_processes`).
- **Terminal Execution:** Controlled CMD and PowerShell execution with strict timeouts (`execute_terminal_command`).

---

## 3-Tier Security System & Audit Logging

Ares implements a mandatory security boundary before executing any tool:

| Permission Level | Description | Example Actions | Execution Policy |
| :--- | :--- | :--- | :--- |
| **LEVEL 1 — SAFE** | Read-only inspection & app launch | `open_application`, `get_system_status`, `list_files`, `read_file`, `take_screenshot` | Auto-executed |
| **LEVEL 2 — MODIFY** | Desktop input & file creation | `create_file`, `edit_file`, `move_file`, `type_text`, `mouse_click`, `close_application` | Auto-executed with audit notification |
| **LEVEL 3 — HIGH RISK** | Deletion, system alteration, arbitrary CLI | `delete_file`, `execute_terminal_command` | **Explicit user confirmation required** |

### Safety Guardrails:
- **Restricted Path Protection:** Critical Windows paths (`C:\Windows`, `C:\Program Files`, system volumes) are blocked from deletion or tampering.
- **Dangerous Command Filter:** Destructive commands (e.g. `format`, `diskpart`, `rmdir /s`, `reg delete`) are blocked or escalated.
- **Fail-safe:** Moving the mouse to any screen corner immediately halts GUI automation via PyAutoGUI failsafe.
- **Voice Confirmation:** For Level 3 operations, Ares asks you aloud: *"This action requires your confirmation. Should I proceed?"* and listens for your speech authorization.
- **Audit Logging:** Every action, timestamp, parameters, approval decision, and outcome are logged into `logs/ares_audit.log`.

---

## Architecture

```text
User says: "Hey Ares, open notepad and write hello"
           ↓
Wake Word Detector ("Hey Ares!" spotted) + Audio Chime
           ↓
Ares LLM Brain (Qwen 2.5 1.5B on CUDA)
           ↓
Intent Understanding & Multi-Step Planning
           ↓
Tool Selection / Function Calling (<tool_call>)
           ↓
Ares Security & Permission Controller
           ↓
Ares Hands Execution Layer (Windows OS)
           ↓
Execution Verification & Context Feedback
           ↓
Ares Voice & Text Response (Piper TTS)
```

---

## Project Structure

```
Ares AI/
├── ares/
│   ├── config.py           # Hardware settings and defaults (.env override)
│   ├── model.py            # Qwen 1.5B loader (bf16 on CUDA, strictly ~3.1 GB VRAM)
│   ├── cli.py              # CLI commands: wakeup, voice, chat, task, download, info, speak, transcribe
│   ├── hands/              # Ares Hands (Desktop Control & Autonomous Execution)
│   │   ├── agent.py        # Multi-step task execution engine
│   │   ├── apps.py         # Dynamic app launcher & process management
│   │   ├── files.py        # File lifecycle (create, read, edit, move, search, delete)
│   │   ├── gui.py          # Mouse, keyboard, window inspection, and screenshots
│   │   ├── security.py     # 3-tier permission controller, path protection, and audit logger
│   │   ├── system.py       # Hardware, RAM, CPU, GPU, battery monitoring
│   │   ├── terminal.py     # Controlled CMD/PowerShell execution
│   │   ├── tools.py        # Tool registry and Qwen function calling schemas
│   │   └── types.py        # Structured ToolResult and Permission dataclasses
│   ├── runtime/
│   │   └── generate.py     # Streaming generation & prompt building
│   └── voice/
│       ├── audio.py        # Mic capture (Push-to-Talk / VAD) & sound player
│       ├── stt.py          # Whisper speech recognition (CPU multi-threaded)
│       ├── tts.py          # Piper neural TTS (ONNX CPU)
│       ├── wakeword.py     # Continuous "Hey Ares!" wake word detector & chime generator
│       └── pipeline.py     # End-to-end voice assistant conversation loop with Hands
├── config/
│   └── ares_hands.json     # Configuration file for permissions and app mappings
├── logs/
│   └── ares_audit.log      # Append-only security audit log
├── screenshots/            # Captured screenshots
├── tests/                  # Unit and integration test suites
│   ├── test_hands.py       # Desktop control & security unit tests
│   └── test_wakeword.py    # Wake-word detection unit tests
├── requirements.txt        # Python package dependencies
├── run.bat                 # One-click Windows runner (Push-to-Talk)
├── wakeup.bat              # One-click Auto-Wakeup runner ("Hey Ares!")
└── run.py                  # Python launcher entrypoint
```

---

## Running Ares

```bash
# 1. Auto-Wakeup Mode (Say "Hey Ares!")
wakeup.bat
# or
run wakeup

# 2. Voice Desktop Assistant (Push-to-Talk)
run

# 3. Interactive Terminal Chat with Hands
run chat

# 4. Direct One-Shot Task
run task "Check system status and report battery percentage"
run task "Open notepad and type Hello World"

# 5. Run Test Suites
venv\Scripts\python -m unittest tests/test_hands.py
venv\Scripts\python -m unittest tests/test_wakeword.py
```
