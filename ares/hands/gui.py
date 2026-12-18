"""Mouse, keyboard, window, and screenshot automation for Windows."""

from datetime import datetime
from pathlib import Path
import time
from typing import Optional
from PIL import ImageGrab
import pyautogui
import pygetwindow as gw
import pyperclip

from ares.hands.types import ToolResult


# Enable PyAutoGUI failsafe (moving mouse to corner raises an exception to abort)
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05


def mouse_click(x: int, y: int, button: str = "left", double: bool = False) -> ToolResult:
    """Move cursor to (x, y) and click."""
    width, height = pyautogui.size()
    if not (0 <= x <= width and 0 <= y <= height):
        return ToolResult(
            success=False,
            output="",
            error=f"Coordinates ({x}, {y}) out of screen bounds ({width}x{height}).",
        )

    try:
        pyautogui.moveTo(x, y, duration=0.2)
        if double:
            pyautogui.doubleClick(x, y, button=button)
        else:
            pyautogui.click(x, y, button=button)
        return ToolResult(
            success=True,
            output=f"Clicked at ({x}, {y}) with button='{button}'{' (double)' if double else ''}.",
            data={"x": x, "y": y, "button": button, "double": double},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Mouse click failed: {e}")


def mouse_move(x: int, y: int) -> ToolResult:
    """Move mouse cursor to (x, y)."""
    width, height = pyautogui.size()
    if not (0 <= x <= width and 0 <= y <= height):
        return ToolResult(
            success=False,
            output="",
            error=f"Coordinates ({x}, {y}) out of screen bounds ({width}x{height}).",
        )

    try:
        pyautogui.moveTo(x, y, duration=0.2)
        return ToolResult(
            success=True,
            output=f"Cursor moved to ({x}, {y}).",
            data={"x": x, "y": y},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Mouse move failed: {e}")


def mouse_scroll(clicks: int) -> ToolResult:
    """Scroll mouse wheel vertically (positive = up, negative = down)."""
    try:
        pyautogui.scroll(clicks)
        return ToolResult(
            success=True,
            output=f"Scrolled {'up' if clicks > 0 else 'down'} by {abs(clicks)} clicks.",
            data={"clicks": clicks},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Mouse scroll failed: {e}")


def type_text(text: str, paste: bool = True) -> ToolResult:
    """Type or paste text into the currently active element."""
    try:
        if paste:
            # Clipboard paste handles unicode, quotes, and newlines reliably
            old_clip = ""
            try:
                old_clip = pyperclip.paste()
            except Exception:
                pass
            pyperclip.copy(text)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.1)
            # Restore previous clipboard after a brief delay
            try:
                pyperclip.copy(old_clip)
            except Exception:
                pass
        else:
            pyautogui.write(text, interval=0.01)

        return ToolResult(
            success=True,
            output=f"Typed {len(text)} characters.",
            data={"length": len(text)},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Typing failed: {e}")


def press_key(key: str) -> ToolResult:
    """Press a single key or key combination (e.g. 'enter', 'ctrl+c', 'win+r', 'alt+tab')."""
    key_clean = key.strip().lower()
    try:
        if "+" in key_clean:
            keys = [k.strip() for k in key_clean.split("+")]
            # Map common names
            mapped = []
            for k in keys:
                if k in ("win", "windows", "super", "cmd"):
                    mapped.append("win")
                elif k in ("ctl", "control"):
                    mapped.append("ctrl")
                else:
                    mapped.append(k)
            pyautogui.hotkey(*mapped)
        else:
            k = key_clean
            if k in ("win", "windows", "super", "cmd"):
                k = "win"
            pyautogui.press(k)

        return ToolResult(
            success=True,
            output=f"Pressed key combination: '{key}'",
            data={"key": key},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Key press '{key}' failed: {e}")


def get_active_window() -> ToolResult:
    """Get title and geometry of currently active window."""
    try:
        win = gw.getActiveWindow()
        if not win or not win.title:
            return ToolResult(
                success=True,
                output="No active desktop window identified.",
                data={"active": False},
            )

        info = {
            "title": win.title,
            "left": win.left,
            "top": win.top,
            "width": win.width,
            "height": win.height,
            "is_maximized": win.isMaximized,
        }
        return ToolResult(
            success=True,
            output=f"Active window: '{win.title}' (pos: {win.left},{win.top} size: {win.width}x{win.height})",
            data=info,
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Window inspection failed: {e}")


def list_windows(limit: int = 15) -> ToolResult:
    """List open and visible application windows on the desktop."""
    try:
        windows = gw.getAllWindows()
        visible = []
        for w in windows:
            title = (w.title or "").strip()
            if title and w.visible and w.width > 50 and w.height > 50:
                visible.append({"title": title, "width": w.width, "height": w.height})
                if len(visible) >= limit:
                    break

        summary = "\n".join([f"- {v['title']} ({v['width']}x{v['height']})" for v in visible])
        return ToolResult(
            success=True,
            output=f"Found {len(visible)} visible windows:\n{summary}",
            data={"windows": visible},
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to list windows: {e}")


def take_screenshot(output_path: Optional[str] = None) -> ToolResult:
    """Capture the full screen and save as an image file."""
    try:
        screenshots_dir = Path("screenshots")
        screenshots_dir.mkdir(parents=True, exist_ok=True)

        if output_path:
            out = Path(output_path)
            if not out.is_absolute():
                out = screenshots_dir / out
        else:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            out = screenshots_dir / f"screenshot_{stamp}.png"

        out.parent.mkdir(parents=True, exist_ok=True)
        img = ImageGrab.grab()
        img.save(str(out))

        return ToolResult(
            success=True,
            output=f"Screenshot saved to: {out.resolve()} (Resolution: {img.width}x{img.height})",
            data={"path": str(out.resolve()), "width": img.width, "height": img.height},
        )
    except OSError as e:
        return ToolResult(
            success=False,
            output="",
            error=f"Screenshot unavailable: desktop session not accessible ({e}). Ensure screen is unlocked.",
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Screenshot capture failed: {e}")
