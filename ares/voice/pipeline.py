"""Full voice assistant pipeline connecting Whisper STT, Ares LLM Brain, Hands, and Piper TTS."""

from queue import Queue
import re
from threading import Thread
import time
from typing import Generator
import sounddevice as sd
import torch

from ares import config
from ares.hands import AgentEngine, SecurityController, ToolRegistry
from ares.model import load
from ares.voice.stt import WhisperSTT
from ares.voice.tts import PiperTTS
from ares.voice.wakeword import WakeWordDetector, play_wake_chime


class VoiceAssistant:
    """End-to-end voice desktop assistant for Ares with pipelined STT, LLM Agent, and TTS."""

    def __init__(
        self,
        model=None,
        tokenizer=None,
        mode: str | None = None,
        adapter: str | None = None,
        whisper_model: str | None = None,
        piper_voice: str | None = None,
        system_prompt: str | None = None,
        device: str | None = None,
        voice_device: str | None = None,
    ):
        target_device = device or config.DEVICE
        stt_device = voice_device or config.VOICE_DEVICE
        print(f"Initializing Ares: LLM on {target_device.upper()}, Voice on {stt_device.upper()}...")
        if model is None or tokenizer is None:
            self.model, self.tokenizer = load(mode=mode, adapter=adapter, device=target_device)
        else:
            self.model = model
            self.tokenizer = tokenizer

        self.stt = WhisperSTT(model_name=whisper_model, device=stt_device)
        self.tts = PiperTTS(voice_name=piper_voice)

        # Initialize Ares Hands & Security Layer
        self.registry = ToolRegistry()
        self.security = SecurityController(
            audit_log_path="logs/ares_audit.log",
            auto_confirm_level2=True,
            full_autonomy=config.FULL_HAND,
            confirmation_callback=self._voice_confirmation,
        )
        self.agent = AgentEngine(
            model=self.model,
            tokenizer=self.tokenizer,
            registry=self.registry,
            security=self.security,
            max_steps=15,
        )

        self.system_prompt = system_prompt or config.VOICE_SYSTEM_PROMPT
        self.messages: list[dict] = (
            [{"role": "system", "content": self.system_prompt}] if self.system_prompt else []
        )

        # Pre-warm Whisper and Piper to eliminate first-turn latency
        print(f"Warming up voice pipeline on {stt_device.upper()}...")
        self.stt.warmup()
        _ = self.tts.voice  # ensure Piper model is loaded

    def _voice_confirmation(self, prompt_text: str, level) -> bool:
        """Prompt user via speech for Level 3 high-risk actions."""
        print(f"\n[SECURITY CONFIRMATION REQUIRED]\n{prompt_text}")
        try:
            self.tts.speak("This action requires your confirmation. Should I proceed?")
            print("\n[Press ENTER and speak 'yes' to authorize, or 'no' to cancel]")
            resp = self.stt.listen_and_transcribe(push_to_talk=True).strip().lower()
            print(f"Heard: '{resp}'")
            return any(w in resp for w in ("yes", "sure", "proceed", "confirm", "go ahead", "do it", "allow"))
        except Exception:
            return False

    def listen(self, push_to_talk: bool = True) -> str:
        """Listen and transcribe user speech."""
        return self.stt.listen_and_transcribe(push_to_talk=push_to_talk)

    def generate_and_speak(self, user_text: str) -> str:
        """Add user message, execute task with Ares Hands if needed, and speak the reply."""
        self.messages.append({"role": "user", "content": user_text})

        # Run task execution generator
        task_gen = self.agent.execute_task(
            instruction=user_text,
            conversation_history=self.messages[:-1],
            yield_progress=True,
        )

        final_response = ""
        try:
            while True:
                progress = next(task_gen)
                print(f"\n[Ares Hands] {progress}")
        except StopIteration as e:
            final_response = e.value or "Action completed."
        except (KeyboardInterrupt, SystemExit):
            try:
                sd.stop()
            except Exception:
                pass
            raise

        print(f"\nares > {final_response}\n")
        self.messages.append({"role": "assistant", "content": final_response})

        # Speak final response
        try:
            self.tts.speak(final_response)
        except (KeyboardInterrupt, SystemExit):
            try:
                sd.stop()
            except Exception:
                pass
            raise

        return final_response

    def interactive_loop(self, push_to_talk: bool = True):
        """Run interactive conversational voice loop (Push-to-Talk or VAD)."""
        print("\n" + "=" * 50)
        print("         Ares AI Desktop Agent Online")
        print("=" * 50 + "\n")

        # Greet user
        greeting = "Ares online. How can I help you today?"
        print(f"ares > {greeting}")
        try:
            self.tts.speak(greeting)
        except (KeyboardInterrupt, SystemExit):
            try:
                sd.stop()
            except Exception:
                pass
            print("\nExiting Ares Voice. Goodbye!")
            return

        while True:
            try:
                user_text = self.stt.listen_and_transcribe(push_to_talk=push_to_talk)
                user_text = user_text.strip()
                if not user_text:
                    continue

                print(f"you > {user_text}")

                if user_text.lower().rstrip(".!") in ("exit", "quit", "goodbye", "bye", "stop"):
                    farewell = "Goodbye! Ares signing off."
                    print(f"ares > {farewell}")
                    try:
                        self.tts.speak(farewell)
                    except (KeyboardInterrupt, SystemExit):
                        pass
                    break

                self.generate_and_speak(user_text)

            except (KeyboardInterrupt, EOFError, SystemExit):
                try:
                    sd.stop()
                except Exception:
                    pass
                print("\n\nExiting Ares Voice. Goodbye!")
                break
            except Exception as e:
                print(f"\n[Voice Error]: {e}")

    def wake_word_loop(self):
        """Run continuous auto-wakeup mode waiting for 'Hey Ares!'."""
        print("\n" + "=" * 55)
        print("          Ares AI Auto-Wakeup Mode Online")
        print("=" * 55)
        print("Say 'Hey Ares!' anytime to wake up and talk.")
        print("Press Ctrl+C to exit.\n")

        detector = WakeWordDetector(self.stt)

        # Standby confirmation chime
        play_wake_chime()

        while True:
            try:
                print("\r[Standby: Listening for 'Hey Ares!'] ", end="", flush=True)
                matched, full_text, command = detector.listen_for_wake()

                if not matched:
                    continue

                # WAKE WORD DETECTED
                print(f"\n\n[Wake Word Detected]: '{full_text}'")
                play_wake_chime()

                if command:
                    # User spoke command in the same breath, e.g. "Hey Ares, open Chrome"
                    print(f"you > {command}")
                    self.generate_and_speak(command)
                else:
                    # User only said "Hey Ares!"
                    wake_greeting = "Yes? I'm listening."
                    print(f"ares > {wake_greeting}")
                    self.tts.speak(wake_greeting)

                    # Listen for user follow-up instruction via hands-free VAD
                    followup = self.stt.listen_and_transcribe(push_to_talk=False).strip()
                    if followup:
                        print(f"you > {followup}")
                        if followup.lower().rstrip(".!") in ("cancel", "stop", "nevermind", "exit", "quit"):
                            farewell = "Cancelled. Going back to standby."
                            print(f"ares > {farewell}")
                            self.tts.speak(farewell)
                        else:
                            self.generate_and_speak(followup)

                print("\n[Returning to wake-word standby...]")
                time.sleep(0.5)

            except (KeyboardInterrupt, EOFError, SystemExit):
                try:
                    sd.stop()
                except Exception:
                    pass
                print("\n\nExiting Ares Auto-Wakeup. Goodbye!")
                break
            except Exception as e:
                print(f"\n[Wake-word error]: {e}")
