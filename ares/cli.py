"""Unified CLI entrypoint for Ares AI Desktop Agent."""

import argparse
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ares import config


def cmd_download(args):
    from huggingface_hub import snapshot_download

    path = snapshot_download(config.BASE_MODEL)
    print(f"{config.BASE_MODEL} -> {path}")


def cmd_info(args):
    from ares.model import describe, load_model

    model = load_model(mode=args.mode)
    print(describe(model))


def cmd_chat(args):
    from ares.model import load
    from ares.hands import AgentEngine, SecurityController

    device = "cpu" if getattr(args, "cpu", False) else config.DEVICE
    model, tokenizer = load(mode=args.mode, adapter=args.adapter, device=device)
    security = SecurityController(auto_confirm_level2=True, full_autonomy=config.FULL_HAND)
    agent = AgentEngine(model, tokenizer, security=security)

    messages = []
    print("=" * 50)
    print("     Ares Desktop Agent (Text Chat Mode)")
    print("=" * 50)
    print("Ares ready. Ctrl-C or type 'exit' to quit.\n")

    while True:
        try:
            user = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting chat. Goodbye!")
            return
        if not user:
            continue
        if user.lower() in ("exit", "quit"):
            print("Goodbye!")
            return

        task_gen = agent.execute_task(user, conversation_history=messages, yield_progress=True)
        try:
            while True:
                progress = next(task_gen)
                print(f"[Hands] {progress}")
        except StopIteration as e:
            reply = e.value or "Action completed."

        print(f"ares > {reply}\n")
        messages.append({"role": "user", "content": user})
        messages.append({"role": "assistant", "content": reply})


def cmd_task(args):
    from ares.model import load
    from ares.hands import AgentEngine, SecurityController

    device = "cpu" if getattr(args, "cpu", False) else config.DEVICE
    model, tokenizer = load(mode=args.mode, adapter=args.adapter, device=device)
    security = SecurityController(auto_confirm_level2=True, full_autonomy=config.FULL_HAND)
    agent = AgentEngine(model, tokenizer, security=security)

    instruction = args.instruction
    print(f"\n[Ares Task]: {instruction}")
    print("-" * 50)

    task_gen = agent.execute_task(instruction, yield_progress=True)
    try:
        while True:
            progress = next(task_gen)
            print(f"[Hands] {progress}")
    except StopIteration as e:
        print("-" * 50)
        print(f"\nares > {e.value or 'Action completed.'}\n")


def cmd_wakeup(args):
    from ares.voice import VoiceAssistant

    device = "cpu" if getattr(args, "cpu", False) else config.DEVICE
    voice_device = "cpu" if getattr(args, "cpu", False) else config.VOICE_DEVICE
    try:
        assistant = VoiceAssistant(
            mode=getattr(args, "mode", config.LOAD_MODE),
            adapter=getattr(args, "adapter", None),
            whisper_model=getattr(args, "whisper_model", config.WHISPER_MODEL),
            piper_voice=getattr(args, "piper_voice", config.PIPER_VOICE),
            system_prompt=getattr(args, "system", None),
            device=device,
            voice_device=voice_device,
        )
        assistant.wake_word_loop()
    except (KeyboardInterrupt, EOFError):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        print("\n\nExiting Ares Auto-Wakeup. Goodbye!")


def cmd_voice(args):
    from ares.voice import VoiceAssistant

    wakeup = getattr(args, "wakeup", False)
    vad = getattr(args, "vad", False)
    device = "cpu" if getattr(args, "cpu", False) else config.DEVICE
    voice_device = "cpu" if getattr(args, "cpu", False) else config.VOICE_DEVICE
    try:
        assistant = VoiceAssistant(
            mode=getattr(args, "mode", config.LOAD_MODE),
            adapter=getattr(args, "adapter", None),
            whisper_model=getattr(args, "whisper_model", config.WHISPER_MODEL),
            piper_voice=getattr(args, "piper_voice", config.PIPER_VOICE),
            system_prompt=getattr(args, "system", None),
            device=device,
            voice_device=voice_device,
        )
        if wakeup:
            assistant.wake_word_loop()
        else:
            assistant.interactive_loop(push_to_talk=not vad)
    except (KeyboardInterrupt, EOFError):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        print("\n\nExiting Ares Voice. Goodbye!")


def cmd_speak(args):
    from ares.voice import PiperTTS

    tts = PiperTTS(voice_name=args.voice)
    text = args.text
    if not text and args.file:
        from pathlib import Path

        text = Path(args.file).read_text(encoding="utf-8")

    if not text:
        print("Error: No text provided. Pass text as argument or use --file.")
        return

    if args.output:
        out = tts.synthesize_to_file(text, args.output)
        print(f"Saved audio to: {out}")
    else:
        print(f"Speaking: {text}")
        tts.speak(text)


def cmd_ui(args):
    from ares.ui import run_ui
    is_test = getattr(args, "test", False)
    run_ui(is_test=is_test)


def cmd_transcribe(args):
    from ares.voice import WhisperSTT

    stt = WhisperSTT(model_name=args.model)
    text = stt.transcribe(args.file)
    print(text)


def main():
    p = argparse.ArgumentParser(prog="ares")
    p.add_argument("--mode", default=config.LOAD_MODE, choices=["bf16", "4bit"])
    p.add_argument("--cpu", action="store_true", help="run entirely on CPU to save power")
    sub = p.add_subparsers(dest="cmd", required=False)

    sub.add_parser("download").set_defaults(func=cmd_download)
    sub.add_parser("info").set_defaults(func=cmd_info)

    c = sub.add_parser("chat", help="text chat mode with desktop hands")
    c.add_argument("--system")
    c.add_argument("--adapter")
    c.set_defaults(func=cmd_chat)

    u = sub.add_parser("ui", help="launch graphical desktop interface with animated glowing orb")
    u.add_argument("--test", action="store_true", help="run automated UI smoke test and exit")
    u.set_defaults(func=cmd_ui)

    t = sub.add_parser("task", help="one-shot natural language desktop task execution")
    t.add_argument("instruction", help="natural language task instruction")
    t.add_argument("--adapter")
    t.set_defaults(func=cmd_task)

    w = sub.add_parser("wakeup", help="continuous auto-wakeup mode (say 'Hey Ares!')")
    w.add_argument("--system")
    w.add_argument("--adapter")
    w.set_defaults(func=cmd_wakeup)

    vc = sub.add_parser("voice", help="voice desktop assistant mode (default)")
    vc.add_argument("--wakeup", "-w", action="store_true", help="listen for 'Hey Ares!' wake word")
    vc.add_argument("--vad", action="store_true", help="use voice activity detection (hands-free)")
    vc.add_argument("--system")
    vc.add_argument("--adapter")
    vc.add_argument("--whisper-model", default=config.WHISPER_MODEL)
    vc.add_argument("--piper-voice", default=config.PIPER_VOICE)
    vc.set_defaults(func=cmd_voice)

    sp = sub.add_parser("speak", help="text-to-speech with Piper")
    sp.add_argument("text", nargs="?", default="")
    sp.add_argument("--file", "-f", help="read text from file")
    sp.add_argument("--output", "-o", help="save WAV to file")
    sp.add_argument("--voice", default=config.PIPER_VOICE)
    sp.set_defaults(func=cmd_speak)

    ts = sub.add_parser("transcribe", help="transcribe audio file with Whisper")
    ts.add_argument("file", help="path to audio file")
    ts.add_argument("--model", default=config.WHISPER_MODEL)
    ts.set_defaults(func=cmd_transcribe)

    args = p.parse_args()
    try:
        if hasattr(args, "func"):
            args.func(args)
        else:
            cmd_ui(args)
    except (KeyboardInterrupt, EOFError):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        print("\n\nExiting Ares. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
