"""Ares AI Desktop Agent - Graphical User Interface (PyQt6).

Integrates:
- Animated glowing 60 FPS rotating Orb with state-aware pulsing
- Floating Desktop Orb widget: frameless, draggable, stays-on-top, docks at corner
- Multi-step Ares Hands autonomous task execution with real-time tool logs in chat
- Voice input with Whisper STT (Mic button or click Orb to speak)
- Voice output with Piper TTS (real-time spoken responses)
- Background "Hey Ares!" auto-wakeup listener that restores and focuses the window
- Interactive UI security confirmation for Level 3 high-risk actions
"""

import sys
import os
import math
import time
import json
import threading
from pathlib import Path
from typing import Optional, Any

import numpy as np
from PIL import Image
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QPointF, QRectF, QEvent
from PyQt6.QtGui import QPixmap, QPainter, QRadialGradient, QColor, QFont, QCursor
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTextBrowser,
    QLineEdit,
    QPushButton,
    QLabel,
    QMessageBox,
    QFrame,
)

# Resolve project paths
HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent if HERE.name.lower() in ("ui", "ares") else HERE
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SRC = str(HERE / "orb.png")
CLEAN = str(HERE / "orb_clean.png")


def build_orb():
    """Crop orb out of the image and turn black background into transparency."""
    if os.path.exists(CLEAN):
        return
    if not os.path.exists(SRC):
        return
    try:
        im = Image.open(SRC).convert("RGB")
        w, h = im.size
        cx, cy, half = w * 0.498, h * 0.498, h * 0.455
        im = im.crop((int(cx - half), int(cy - half), int(cx + half), int(cy + half)))
        a = np.asarray(im).astype(np.float32)
        alpha = np.clip((a.max(axis=2) - 10) * 1.8, 0, 255)
        n = a.shape[0]
        yy, xx = np.mgrid[0:n, 0:n]
        r = np.hypot(xx - n / 2, yy - n / 2) / (n / 2)
        alpha *= np.clip((1 - r) / 0.15, 0, 1)  # soft circular fade at edge
        out = np.dstack([a, alpha]).astype(np.uint8)
        Image.fromarray(out, "RGBA").save(CLEAN)
    except Exception as e:
        print(f"[UI] Note: build_orb skipped: {e}")


# =====================================================================
# Animated Glowing Orb Widgets
# =====================================================================

class Orb(QWidget):
    """Animated rotating and pulsing glowing Orb widget at 60 FPS."""
    clicked = pyqtSignal()

    def __init__(self, pix: QPixmap, size: int = 200, bob: bool = False, parent=None):
        super().__init__(parent)
        self.pix = pix
        self.bob = bob
        self.angle = 0.0
        self.t = 0.0
        self.speed = 1.0
        self.target = 1.0
        self.glow_color = QColor(90, 120, 255, 75)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def set_state(self, state: str):
        """Adjust speed and glow color according to assistant state."""
        if state == "thinking" or state == "executing":
            self.target = 3.6
            self.glow_color = QColor(255, 140, 60, 95)  # warm orange glow
        elif state == "listening":
            self.target = 2.2
            self.glow_color = QColor(60, 220, 160, 100)  # emerald green glow
        elif state == "speaking":
            self.target = 1.8
            self.glow_color = QColor(140, 100, 255, 90)  # purple glow
        else:  # idle / ready
            self.target = 1.0
            self.glow_color = QColor(90, 120, 255, 75)   # cyber blue glow

    def tick(self):
        self.speed += (self.target - self.speed) * 0.06
        self.angle = (self.angle + 0.35 * self.speed) % 360
        self.t += 0.016 * self.speed
        self.update()

    def showEvent(self, e):
        self.timer.start(16)
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        s = self.width()
        c = s / 2
        dy = 6 * math.sin(self.t * 1.3) if self.bob else 0
        pulse = 1 + 0.04 * math.sin(self.t * 2.2)

        # Dynamic radial glow
        g = QRadialGradient(QPointF(c, c + dy), s * 0.5)
        g.setColorAt(0, self.glow_color)
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(c, c + dy), s * 0.5, s * 0.5)

        # Draw rotating orb
        p.translate(c, c + dy)
        p.rotate(self.angle)
        p.scale(pulse, pulse)
        d = s * 0.9
        p.drawPixmap(QRectF(-d / 2, -d / 2, d, d), self.pix, QRectF(self.pix.rect()))


class FloatingOrb(Orb):
    """Floating desktop widget that stays on top, draggable, docks at corner."""

    def __init__(self, pix: QPixmap):
        super().__init__(pix, size=150, bob=True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setToolTip("Ares AI Desktop Agent - Click to open")
        self._off = None
        self._moved = 0

    def show_at_corner(self):
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            self.move(g.right() - self.width() - 30, g.bottom() - self.height() - 30)
        self.show()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._off = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = 0

    def mouseMoveEvent(self, e):
        if self._off is not None:
            self._moved += 1
            self.move(e.globalPosition().toPoint() - self._off)

    def mouseReleaseEvent(self, e):
        if self._moved < 5 and e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        self._off = None


# =====================================================================
# Background Threads (QThread Workers)
# =====================================================================

class ModelLoaderWorker(QThread):
    """Loads LLM, Ares Hands engine, STT, and TTS in the background."""
    progress = pyqtSignal(str)
    ready = pyqtSignal(object, object, object)  # (agent, stt, tts)
    failed = pyqtSignal(str)

    def __init__(self, is_test: bool = False):
        super().__init__()
        self.is_test = is_test

    def run(self):
        if self.is_test:
            time.sleep(0.2)
            self.ready.emit(None, None, None)
            return

        try:
            self.progress.emit("Loading AI neural libraries & PyTorch CUDA...")
            from ares import config
            from ares.model import load

            self.progress.emit("Loading Ares Hands system execution layer...")
            from ares.hands import AgentEngine, ToolRegistry, SecurityController

            self.progress.emit("Mounting Qwen 1.5B neural core on GPU...")
            model, tokenizer = load(mode=config.LOAD_MODE, device=config.DEVICE)

            self.progress.emit("Registering internet, coding & desktop tools...")
            registry = ToolRegistry()
            security = SecurityController(
                audit_log_path="logs/ares_audit.log",
                auto_confirm_level2=True,
                full_autonomy=config.FULL_HAND,
            )
            agent = AgentEngine(
                model=model,
                tokenizer=tokenizer,
                registry=registry,
                security=security,
                max_steps=15,
                max_tokens=config.MAX_NEW_TOKENS,
            )

            self.progress.emit("Connecting speech & audio pipeline...")
            from ares.voice.stt import WhisperSTT
            from ares.voice.tts import PiperTTS
            stt = WhisperSTT(device=config.VOICE_DEVICE)
            tts = PiperTTS()

            self.progress.emit("Ready")
            self.ready.emit(agent, stt, tts)
        except Exception as e:
            self.failed.emit(str(e))


class AgentTaskWorker(QThread):
    """Executes multi-step desktop tasks and chats asynchronously."""
    step_progress = pyqtSignal(str)
    reply_ready = pyqtSignal(str, str)  # (user_instruction, final_response)
    task_error = pyqtSignal(str)
    confirmation_requested = pyqtSignal(str, str, dict)  # (tool_name, reason, args)

    def __init__(self, agent, instruction: str, history: list[dict], confirm_callback=None):
        super().__init__()
        self.agent = agent
        self.instruction = instruction
        self.history = history
        self._confirm_event = threading.Event()
        self._confirm_result = False

        if self.agent and hasattr(self.agent, "security"):
            self.agent.security.confirmation_callback = self._handle_security_confirmation

    def _handle_security_confirmation(self, prompt: str, level) -> bool:
        """Called by SecurityController for Level 3 high-risk actions."""
        self._confirm_event.clear()
        self._confirm_result = False
        self.confirmation_requested.emit(prompt, getattr(level, "name", "LEVEL_3"), {})
        self._confirm_event.wait(timeout=60.0)
        return self._confirm_result

    def provide_confirmation(self, approved: bool):
        self._confirm_result = approved
        self._confirm_event.set()

    def run(self):
        if not self.agent:
            # Fallback mock for testing or offline UI evaluation
            time.sleep(0.8)
            self.step_progress.emit("Checking active system windows...")
            time.sleep(0.4)
            self.reply_ready.emit(self.instruction, f"Executed command: '{self.instruction}'. Ares is ready.")
            return

        try:
            task_gen = self.agent.execute_task(
                instruction=self.instruction,
                conversation_history=self.history,
                yield_progress=True,
            )

            final_reply = ""
            while True:
                try:
                    step = next(task_gen)
                    self.step_progress.emit(step)
                except StopIteration as e:
                    final_reply = e.value or "Action completed successfully."
                    break

            self.reply_ready.emit(self.instruction, final_reply)
        except Exception as e:
            self.task_error.emit(str(e))


class VoiceRecordWorker(QThread):
    """Records audio from microphone and transcribes using Whisper STT."""
    started_recording = pyqtSignal()
    finished_recording = pyqtSignal()
    transcription_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, stt):
        super().__init__()
        self.stt = stt
        self.stop_event = threading.Event()

    def stop_recording(self):
        self.stop_event.set()

    def run(self):
        if not self.stt:
            time.sleep(0.5)
            self.transcription_ready.emit("Open Notepad")
            return

        try:
            self.started_recording.emit()
            text = self.stt.listen_and_transcribe(push_to_talk=False, stop_event=self.stop_event)
            self.finished_recording.emit()
            if text:
                self.transcription_ready.emit(text)
        except Exception as e:
            self.finished_recording.emit()
            self.error_occurred.emit(str(e))


class WakeWordWorker(QThread):
    """Background listener for 'Hey Ares!' wake word."""
    wake_detected = pyqtSignal(str, str)  # (full_text, command)

    def __init__(self, stt):
        super().__init__()
        self.stt = stt
        self._running = True
        self._paused = False

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def stop(self):
        self._running = False
        self.wait(1000)

    def run(self):
        if not self.stt:
            return

        try:
            from ares.voice.wakeword import WakeWordDetector
            detector = WakeWordDetector(self.stt)

            while self._running:
                if self._paused:
                    time.sleep(0.25)
                    continue

                try:
                    matched, full_text, command = detector.listen_for_wake()
                    if matched and self._running and not self._paused:
                        self.wake_detected.emit(full_text, command)
                except Exception:
                    time.sleep(0.5)
        except Exception:
            pass


class TTSWorker(QThread):
    """Speaks responses asynchronously via Piper TTS without blocking UI."""

    def __init__(self, tts, text: str):
        super().__init__()
        self.tts = tts
        self.text = text

    def run(self):
        if not self.tts or not self.text:
            return
        try:
            # Clean markdown formatting for natural speech
            clean = self.text.replace("*", "").replace("`", "").replace("#", "")
            self.tts.speak(clean)
        except Exception:
            pass


# =====================================================================
# Main Application Window
# =====================================================================

class AresWindow(QWidget):
    """Main Ares Desktop Agent Window."""

    def __init__(self, pix: QPixmap, is_test: bool = False):
        super().__init__()
        self.pix = pix
        self.is_test = is_test

        self.agent = None
        self.stt = None
        self.tts = None
        self.history: list[dict] = []
        self.voice_replies_enabled = True
        self.wake_word_enabled = True
        try:
            from ares import config
            self.full_hand_enabled = config.FULL_HAND
        except Exception:
            self.full_hand_enabled = True

        self.worker: Optional[AgentTaskWorker] = None
        self.voice_worker: Optional[VoiceRecordWorker] = None
        self.wake_worker: Optional[WakeWordWorker] = None
        self.tts_worker: Optional[TTSWorker] = None

        self.init_ui()
        self.init_engine()

    def init_ui(self):
        self.setWindowTitle("Ares AI Desktop Agent")
        self.resize(560, 760)
        self.setMinimumSize(480, 640)

        # Styling
        self.setStyleSheet("""
            QWidget {
                background: #05060f;
                color: #e6e9ff;
                font-family: 'Segoe UI', system-ui, sans-serif;
                font-size: 14px;
            }
            QTextBrowser {
                background: #090c1e;
                border: 1px solid #1a224d;
                border-radius: 12px;
                padding: 12px;
                line-height: 1.5;
            }
            QLineEdit {
                background: #0a0e24;
                border: 1px solid #233072;
                border-radius: 10px;
                padding: 10px 14px;
                color: #ffffff;
                font-size: 14px;
            }
            QLineEdit:focus {
                border: 1px solid #485cff;
                background: #0d1230;
            }
            QPushButton {
                background: #3444eb;
                border: none;
                border-radius: 10px;
                padding: 10px 18px;
                color: white;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #5061ff;
            }
            QPushButton:pressed {
                background: #2533bf;
            }
            QPushButton#mic_btn {
                background: #141b3d;
                border: 1px solid #263673;
                font-size: 16px;
                padding: 10px 14px;
            }
            QPushButton#mic_btn:hover {
                background: #202d66;
            }
            QPushButton#toggle_btn {
                background: #0f1533;
                border: 1px solid #1f2b60;
                font-size: 12px;
                padding: 6px 12px;
                border-radius: 8px;
                color: #a8b8f0;
            }
            QPushButton#toggle_btn:hover {
                background: #1b265c;
                color: #ffffff;
            }
        """)

        # Main Layout
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(20, 16, 20, 16)
        root_lay.setSpacing(12)

        # Top Control Bar (Status + Toggles)
        top_bar = QHBoxLayout()
        self.status_badge = QLabel("🔵 INITIALIZING...")
        self.status_badge.setStyleSheet("font-size: 11px; font-weight: bold; color: #738aff; letter-spacing: 1px;")

        self.btn_tts_toggle = QPushButton("🔊 Voice: ON")
        self.btn_tts_toggle.setObjectName("toggle_btn")
        self.btn_tts_toggle.clicked.connect(self.toggle_tts)

        self.btn_wake_toggle = QPushButton("🎙️ Auto-Wake: ON")
        self.btn_wake_toggle.setObjectName("toggle_btn")
        self.btn_wake_toggle.clicked.connect(self.toggle_wake)

        self.btn_full_hand = QPushButton("🔓 Full Hand: ON" if self.full_hand_enabled else "🔒 Safe Mode")
        self.btn_full_hand.setObjectName("toggle_btn")
        self.btn_full_hand.setToolTip("Toggle autonomous PC coding, internet exploration & terminal execution")
        self.btn_full_hand.clicked.connect(self.toggle_full_hand)

        self.btn_clear = QPushButton("🗑️")
        self.btn_clear.setObjectName("toggle_btn")
        self.btn_clear.setToolTip("Clear Chat")
        self.btn_clear.clicked.connect(self.clear_chat)

        top_bar.addWidget(self.status_badge)
        top_bar.addStretch()
        top_bar.addWidget(self.btn_full_hand)
        top_bar.addWidget(self.btn_tts_toggle)
        top_bar.addWidget(self.btn_wake_toggle)
        top_bar.addWidget(self.btn_clear)
        root_lay.addLayout(top_bar)

        # Center Animated Orb
        self.orb = Orb(self.pix, 180)
        self.orb.clicked.connect(self.toggle_voice_recording)
        self.floating = FloatingOrb(self.pix)
        self.floating.clicked.connect(self.restore)

        # Title & Subtitle
        title = QLabel("A R E S")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; letter-spacing: 8px; color: #a4b6ff; margin-top: 4px;")

        subtitle = QLabel("AUTONOMOUS WINDOWS DESKTOP AGENT")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 10px; letter-spacing: 3px; color: #5a6baf; margin-bottom: 4px;")

        root_lay.addWidget(self.orb, alignment=Qt.AlignmentFlag.AlignCenter)
        root_lay.addWidget(title)
        root_lay.addWidget(subtitle)

        # Chat Transcript Area
        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(True)
        self.chat.append(
            "<div style='margin: 6px 0; padding: 12px 16px; background: #0c1228; border-left: 3px solid #3d52ff; border-radius: 8px;'>"
            "<b style='color:#a4b6ff; font-size:15px;'>⚡ Starting Ares AI Desktop Agent...</b><br/>"
            "<span style='color:#758edb; font-size:12px;'>Loading neural core, GPU drivers, and desktop hands...</span>"
            "</div>"
        )
        root_lay.addWidget(self.chat, stretch=1)

        # Bottom Input Row
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)

        self.mic_btn = QPushButton("🎙️")
        self.mic_btn.setObjectName("mic_btn")
        self.mic_btn.setToolTip("Click to speak (Whisper Voice Input)")
        self.mic_btn.clicked.connect(self.toggle_voice_recording)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask anything, research the internet, write/run code, or control your PC...")
        self.input.returnPressed.connect(self.send_text)

        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self.send_text)

        bottom_row.addWidget(self.mic_btn)
        bottom_row.addWidget(self.input, stretch=1)
        bottom_row.addWidget(self.send_btn)
        root_lay.addLayout(bottom_row)

    # ---------------- Initialization & Workers ----------------

    def init_engine(self):
        """Asynchronously load model and backend without freezing UI."""
        self.loader = ModelLoaderWorker(is_test=self.is_test)
        self.loader.progress.connect(self.on_loader_progress)
        self.loader.ready.connect(self.on_loader_ready)
        self.loader.failed.connect(self.on_loader_failed)
        self.loader.start()

    def on_loader_progress(self, msg: str):
        self.status_badge.setText(f"🔵 {msg.upper()}")
        self.chat.append(
            f"<div style='margin: 2px 0 2px 14px; color: #58a6ff; font-size: 12px; font-family: Segoe UI, sans-serif;'>"
            f"✓ <i>{msg}</i></div>"
        )
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_loader_ready(self, agent, stt, tts):
        self.agent = agent
        if self.agent and hasattr(self.agent, "security"):
            self.agent.security.full_autonomy = self.full_hand_enabled
        self.stt = stt
        self.tts = tts
        self.set_state("ready")
        self.status_badge.setText("🟢 ONLINE")

        # Welcome message
        self.chat.append(
            "<div style='margin: 10px 0; padding: 12px 16px; background: #081c2b; border-left: 3px solid #2ecc71; border-radius: 8px;'>"
            "<b style='color:#2ecc71; font-size:15px;'>🟢 Ares AI Agent Online & Ready!</b><br/>"
            "<div style='color:#c9d7ff; font-size:12px; margin-top:6px; line-height:1.6;'>"
            "• <b>Think & Evaluate</b>: Plans steps, checks facts, and verifies outputs before answering<br/>"
            "• <b>Explore Internet</b>: Live web search, webpage reading, docs lookup & file downloads<br/>"
            "• <b>PC Coding & Full Hand</b>: Read/search/patch files, run Python & terminal commands<br/>"
            "• Say <b>'Hey Ares!'</b> or click the <b>Orb</b> / 🎙️ button to speak</div></div>"
        )
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

        # Start wake word listener
        if self.stt and self.wake_word_enabled and not self.is_test:
            self.start_wake_word()

    def on_loader_failed(self, err: str):
        self.status_badge.setText("🔴 INIT ERROR")
        self.chat.append(f"<p style='color:#ff6b6b;'><b>Startup Error:</b> {err}</p>")

    def set_state(self, state: str):
        """Set visual state for main and floating orbs."""
        self.orb.set_state(state)
        self.floating.set_state(state)

    # ---------------- Chat & Task Execution ----------------

    def send_text(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.execute_user_command(text)

    def execute_user_command(self, text: str):
        """Submit command to Ares Hands agent."""
        if self.worker and self.worker.isRunning():
            return

        # Pause wake word to avoid microphone contention
        if self.wake_worker:
            self.wake_worker.pause()

        import html as _html
        safe_user = _html.escape(text).replace("\n", "<br/>")
        self.chat.append(f"<p style='margin: 6px 0;'><b style='color:#7f8cff;'>You:</b> {safe_user}</p>")
        self.set_state("executing")
        self.status_badge.setText("⚙️ EXECUTING...")
        self.send_btn.setEnabled(False)

        self.worker = AgentTaskWorker(self.agent, text, list(self.history))
        self.worker.step_progress.connect(self.on_step_progress)
        self.worker.reply_ready.connect(self.on_task_reply)
        self.worker.task_error.connect(self.on_task_error)
        self.worker.confirmation_requested.connect(self.on_security_confirmation)
        self.worker.start()

    def on_step_progress(self, step: str):
        """Display real-time reasoning thoughts and tool execution progress."""
        clean_step = step.replace("<", "&lt;").replace(">", "&gt;")
        if clean_step.startswith("[Thought] "):
            thought_body = clean_step[len("[Thought] "):]
            self.chat.append(
                f"<div style='margin: 3px 0 3px 14px; color: #b794f4; font-size: 12px; font-family: Segoe UI, sans-serif;'>"
                f"🧠 <i>{thought_body}</i></div>"
            )
        else:
            self.chat.append(
                f"<div style='margin: 3px 0 3px 14px; color: #58a6ff; font-size: 12px; font-family: Consolas, monospace;'>"
                f"⚙️ <i>{clean_step}</i></div>"
            )
        # Scroll to bottom
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_task_reply(self, user_text: str, reply: str):
        import html as _html
        clean_reply = _html.escape(reply).replace("\n", "<br/>")
        self.chat.append(f"<p style='margin: 8px 0;'><b style='color:#ffb060;'>Ares:</b> {clean_reply}</p>")

        self.history.append({"role": "user", "content": user_text})
        self.history.append({"role": "assistant", "content": reply})

        self.set_state("ready")
        self.status_badge.setText("🟢 ONLINE")
        self.send_btn.setEnabled(True)

        # Spoken audio reply
        if self.voice_replies_enabled and self.tts:
            self.set_state("speaking")
            self.tts_worker = TTSWorker(self.tts, reply)
            self.tts_worker.finished.connect(lambda: self.set_state("ready"))
            self.tts_worker.start()

        # Resume wake-word listener
        if self.wake_worker and self.wake_word_enabled:
            self.wake_worker.resume()

    def on_task_error(self, err: str):
        self.chat.append(f"<p style='color:#ff6b6b;'><b>Error:</b> {err}</p>")
        self.set_state("ready")
        self.status_badge.setText("🟢 ONLINE")
        self.send_btn.setEnabled(True)
        if self.wake_worker and self.wake_word_enabled:
            self.wake_worker.resume()

    def on_security_confirmation(self, prompt: str, level: str, args: dict):
        """Prompt user via graphical dialog for Level 3 high-risk actions."""
        res = QMessageBox.question(
            self,
            "Ares Security Authorization",
            f"Ares is requesting permission to execute an action:\n\n{prompt}\n\nAuthorize execution?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        approved = (res == QMessageBox.StandardButton.Yes)
        if self.worker:
            self.worker.provide_confirmation(approved)

    # ---------------- Voice Recording & Wake Word ----------------

    def toggle_voice_recording(self):
        """Start or stop recording speech from microphone."""
        if self.voice_worker and self.voice_worker.isRunning():
            self.voice_worker.stop_recording()
            return

        if self.wake_worker:
            self.wake_worker.pause()

        self.voice_worker = VoiceRecordWorker(self.stt)
        self.voice_worker.started_recording.connect(self.on_recording_started)
        self.voice_worker.finished_recording.connect(self.on_recording_finished)
        self.voice_worker.transcription_ready.connect(self.on_transcription_ready)
        self.voice_worker.error_occurred.connect(self.on_recording_error)
        self.voice_worker.start()

    def on_recording_started(self):
        self.set_state("listening")
        self.status_badge.setText("🎙️ LISTENING...")
        self.mic_btn.setStyleSheet("background: #c72c41; color: white;")

    def on_recording_finished(self):
        self.mic_btn.setStyleSheet("")
        self.set_state("ready")
        self.status_badge.setText("🟢 ONLINE")

    def on_transcription_ready(self, text: str):
        if text.strip():
            self.execute_user_command(text.strip())

    def on_recording_error(self, err: str):
        self.chat.append(f"<p style='color:#ff9e9e;'><i>[Voice Input]: {err}</i></p>")
        if self.wake_worker and self.wake_word_enabled:
            self.wake_worker.resume()

    def start_wake_word(self):
        """Start background 'Hey Ares!' wake word detector."""
        if self.wake_worker and self.wake_worker.isRunning():
            return
        self.wake_worker = WakeWordWorker(self.stt)
        self.wake_worker.wake_detected.connect(self.on_wake_word_detected)
        self.wake_worker.start()

    def on_wake_word_detected(self, full_text: str, command: str):
        """Handle wake word event even when window is minimized or in floating mode."""
        self.restore()

        try:
            from ares.voice.wakeword import play_wake_chime
            play_wake_chime()
        except Exception:
            pass

        if command:
            self.execute_user_command(command)
        else:
            self.chat.append("<p style='margin: 4px 0;'><b style='color:#ffb060;'>Ares:</b> Yes? I'm listening.</p>")
            if self.voice_replies_enabled and self.tts:
                self.tts.speak("Yes? I'm listening.")
            self.toggle_voice_recording()

    # ---------------- Toolbar & Window Controls ----------------

    def toggle_tts(self):
        self.voice_replies_enabled = not self.voice_replies_enabled
        self.btn_tts_toggle.setText("🔊 Voice: ON" if self.voice_replies_enabled else "🔇 Voice: OFF")

    def toggle_wake(self):
        self.wake_word_enabled = not self.wake_word_enabled
        self.btn_wake_toggle.setText("🎙️ Auto-Wake: ON" if self.wake_word_enabled else "💤 Auto-Wake: OFF")
        if self.wake_worker:
            if self.wake_word_enabled:
                self.wake_worker.resume()
            else:
                self.wake_worker.pause()
        elif self.wake_word_enabled and self.stt:
            self.start_wake_word()

    def toggle_full_hand(self):
        self.full_hand_enabled = not self.full_hand_enabled
        self.btn_full_hand.setText("🔓 Full Hand: ON" if self.full_hand_enabled else "🔒 Safe Mode")
        if self.agent and hasattr(self.agent, "security"):
            self.agent.security.full_autonomy = self.full_hand_enabled

    def clear_chat(self):
        self.chat.clear()
        self.history.clear()
        self.chat.append("<p style='color:#6d7ea8;'><i>Chat transcript cleared.</i></p>")

    # Minimize to floating corner orb
    def changeEvent(self, e):
        if e.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self.to_orb)
        super().changeEvent(e)

    def to_orb(self):
        self.hide()
        self.floating.show_at_corner()

    def restore(self):
        self.floating.hide()
        self.setWindowState(Qt.WindowState.WindowNoState)
        self.show()
        self.activateWindow()

    def closeEvent(self, e):
        if self.wake_worker:
            self.wake_worker.stop()
        if self.floating:
            self.floating.close()
        super().closeEvent(e)


# =====================================================================
# Entrypoint & CLI Wrapper
# =====================================================================

def main():
    build_orb()
    app = QApplication(sys.argv)

    # Check for test mode
    is_test = "--test" in sys.argv

    pix = QPixmap(CLEAN if os.path.exists(CLEAN) else SRC)
    win = AresWindow(pix, is_test=is_test)
    win.show()

    if is_test:
        # Automated self-test of UI rendering and orb minimizing/restoration
        QTimer.singleShot(400, lambda: win.execute_user_command("Test Command"))
        QTimer.singleShot(1000, lambda: win.to_orb())
        QTimer.singleShot(1500, lambda: (win.restore(), app.quit()))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
