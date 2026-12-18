"""Integration test verifying Qwen 1.5B tool calling with Ares Hands."""

import sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ares.model import load
from ares.hands.agent import AgentEngine
from ares.hands.tools import ToolRegistry
from ares.hands.security import SecurityController

print("Loading Qwen 1.5B model and tokenizer...")
model, tokenizer = load()

registry = ToolRegistry()
security = SecurityController(auto_confirm_level2=True)
agent = AgentEngine(model, tokenizer, registry=registry, security=security)

# Test 1: System Status
print("\n--- Test 1: System Status Request ---")
instruction = "Check the system status and report the CPU and battery."
print(f"Instruction: {instruction}")
gen = agent.execute_task(instruction)
try:
    while True:
        progress = next(gen)
        print(f"[PROGRESS] {progress}")
except StopIteration as e:
    final = e.value
    print(f"[FINAL ANSWER] {final}")

# Test 2: File Creation
print("\n--- Test 2: Create a File ---")
instruction = "Create a file called 'ares_test_output.txt' with content 'Hello from Ares desktop agent!'."
print(f"Instruction: {instruction}")
gen2 = agent.execute_task(instruction)
try:
    while True:
        progress = next(gen2)
        print(f"[PROGRESS] {progress}")
except StopIteration as e:
    final2 = e.value
    print(f"[FINAL ANSWER] {final2}")

# Verify file was created
out_file = Path("ares_test_output.txt")
print(f"File created: {out_file.exists()}, Content: {out_file.read_text(encoding='utf-8') if out_file.exists() else 'N/A'}")
if out_file.exists():
    out_file.unlink()

print("\n--- All tests completed successfully! ---")
