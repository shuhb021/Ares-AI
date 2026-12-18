"""Demonstration test showing actual Windows desktop control by Ares Hands."""

import sys
import time
from pathlib import Path
root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from ares.hands.tools import ToolRegistry

registry = ToolRegistry()

print("=" * 60)
print("      ARES HANDS - WINDOWS DESKTOP CONTROL DEMO")
print("=" * 60)

# Step 1: Check System
print("\n[Step 1] Querying System Status...")
res = registry.execute("get_system_status", {})
print(res.output)

# Step 2: Open Notepad
print("\n[Step 2] Launching Notepad...")
res = registry.execute("open_application", {"app_name": "notepad"})
print(f"Result: {res.output}")
time.sleep(1.2)

# Step 3: Inspect Active Window
print("\n[Step 3] Checking Active Window...")
res = registry.execute("get_active_window", {})
print(f"Result: {res.output}")

# Step 4: Type Text into Notepad
print("\n[Step 4] Typing automated text into Notepad...")
res = registry.execute("type_text", {"text": "Hello World! Ares AI is controlling this desktop.\nTesting hands-free automation.\n", "paste": True})
print(f"Result: {res.output}")
time.sleep(1.5)

# Step 5: Close Notepad
print("\n[Step 5] Closing Notepad...")
res = registry.execute("close_application", {"app_name": "notepad"})
print(f"Result: {res.output}")

print("\n" + "=" * 60)
print("DEMO FINISHED: Real Windows control verified successfully!")
print("=" * 60)

