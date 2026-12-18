"""Application resolution, launch, and process management for Windows."""

import os
from pathlib import Path
import shutil
import subprocess
import time
import winreg
import psutil

from ares.hands.types import ToolResult


# Common aliases and Windows URI protocols
APP_ALIASES = {
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "notepad": "notepad.exe",
    "text editor": "notepad.exe",
    "editor": "code",
    "vscode": "code",
    "vs code": "code",
    "chrome": "chrome",
    "google chrome": "chrome",
    "browser": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "my computer": "explorer.exe",
    "files": "explorer.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "settings": "ms-settings:",
    "windows settings": "ms-settings:",
    "paint": "mspaint.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "spotify": "spotify",
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "chatgpt": "https://chatgpt.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
}


def resolve_executable_from_registry(app_name: str) -> str | None:
    """Check Windows App Paths registry keys for registered application paths."""
    search_name = app_name.lower().strip()
    if not search_name.endswith(".exe"):
        search_targets = [search_name, f"{search_name}.exe"]
    else:
        search_targets = [search_name]

    reg_locations = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\App Paths"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\App Paths"),
    ]

    for root, subkey in reg_locations:
        try:
            with winreg.OpenKey(root, subkey) as base_key:
                num_keys = winreg.QueryInfoKey(base_key)[0]
                for i in range(num_keys):
                    key_name = winreg.EnumKey(base_key, i)
                    key_lower = key_name.lower()
                    for target in search_targets:
                        if target == key_lower or key_lower.startswith(target):
                            with winreg.OpenKey(base_key, key_name) as app_key:
                                try:
                                    path = winreg.QueryValue(app_key, None)
                                    if path and Path(path).exists():
                                        return str(path)
                                except Exception:
                                    pass
        except Exception:
            pass
    return None


def open_url(url: str) -> ToolResult:
    """Open any website, URL, or web search in the default web browser."""
    import urllib.parse
    import webbrowser

    clean_url = url.strip()
    if not clean_url:
        return ToolResult(success=False, output="", error="No URL provided.")

    # Check and format URL prefix
    if not clean_url.startswith(("http://", "https://", "ftp://", "file://")):
        if clean_url.startswith("www."):
            clean_url = "https://" + clean_url
        elif "." in clean_url and " " not in clean_url and not clean_url.endswith((".exe", ".bat", ".cmd")):
            clean_url = "https://" + clean_url
        else:
            clean_url = f"https://www.google.com/search?q={urllib.parse.quote(clean_url)}"

    # 1. Try python webbrowser
    try:
        if webbrowser.open(clean_url):
            time.sleep(0.5)
            return ToolResult(
                success=True,
                output=f"Opened URL '{clean_url}' in web browser.",
                data={"url": clean_url},
            )
    except Exception:
        pass

    # 2. Try Windows shell start
    try:
        subprocess.Popen(f'start "" "{clean_url}"', shell=True)
        time.sleep(0.5)
        return ToolResult(
            success=True,
            output=f"Opened URL '{clean_url}' via Windows shell.",
            data={"url": clean_url},
        )
    except Exception as e:
        return ToolResult(
            success=False,
            output="",
            error=f"Failed to open URL '{clean_url}': {e}",
        )


def open_application(app_name: str, arguments: str = "") -> ToolResult:
    """Launch an application on Windows by its name or alias with optional arguments or URL."""
    name_clean = app_name.strip()
    if not name_clean:
        return ToolResult(success=False, output="", error="No application name provided.")

    # 0. Check if input is a web URL or domain
    if name_clean.lower().startswith(("http://", "https://", "www.")) or (
        "." in name_clean and ("/" in name_clean or name_clean.lower().endswith((".com", ".org", ".net", ".io", ".in", ".edu", ".tv")))
    ):
        return open_url(name_clean)

    target = APP_ALIASES.get(name_clean.lower(), name_clean)
    if target.startswith(("http://", "https://")):
        return open_url(target)

    # Parse arguments if combined in app_name (e.g. "chrome https://www.youtube.com")
    args_list = []
    if arguments.strip():
        args_list = arguments.strip().split()
    elif " " in name_clean and not name_clean.lower().startswith(("ms-settings:", "file explorer")):
        parts = name_clean.split(maxsplit=1)
        base = parts[0].lower()
        if base in APP_ALIASES or base.endswith(".exe") or resolve_executable_from_registry(base) or shutil.which(base):
            target = APP_ALIASES.get(base, base)
            name_clean = base
            args_list = parts[1].split()

    # 1. Check URI protocol (e.g. ms-settings:)
    if ":" in target and not Path(target).is_absolute() and not target.endswith(".exe"):
        try:
            os.startfile(target)
            time.sleep(0.5)
            return ToolResult(
                success=True,
                output=f"Launched system service '{target}' successfully.",
                data={"target": target, "method": "protocol"},
            )
        except Exception as e:
            return ToolResult(success=False, output="", error=f"Failed to open URI '{target}': {e}")

    # 2. Check Windows App Paths Registry
    reg_path = resolve_executable_from_registry(target)
    if reg_path:
        try:
            subprocess.Popen([reg_path] + args_list, shell=False)
            time.sleep(0.5)
            extra = f" with arguments '{' '.join(args_list)}'" if args_list else ""
            return ToolResult(
                success=True,
                output=f"Opened '{name_clean}' via '{reg_path}'{extra}.",
                data={"app_name": name_clean, "path": reg_path, "arguments": args_list},
            )
        except Exception as e:
            pass

    # 3. Check system PATH
    which_path = shutil.which(target)
    if which_path:
        try:
            subprocess.Popen([which_path] + args_list, shell=False)
            time.sleep(0.5)
            extra = f" with arguments '{' '.join(args_list)}'" if args_list else ""
            return ToolResult(
                success=True,
                output=f"Opened '{name_clean}' via '{which_path}'{extra}.",
                data={"app_name": name_clean, "path": which_path, "arguments": args_list},
            )
        except Exception as e:
            pass

    # 4. Fallback to Windows ShellExecute via cmd start
    try:
        args_str = f" {' '.join(args_list)}" if args_list else ""
        subprocess.Popen(f'start "" "{target}"{args_str}', shell=True)
        time.sleep(0.8)
        extra = f" with arguments '{' '.join(args_list)}'" if args_list else ""
        return ToolResult(
            success=True,
            output=f"Dispatched launch command for '{name_clean}'{extra}.",
            data={"app_name": name_clean, "target": target, "arguments": args_list},
        )
    except Exception as e:
        return ToolResult(
            success=False,
            output="",
            error=f"Could not locate or launch application '{name_clean}': {e}",
        )


def close_application(app_name: str) -> ToolResult:
    """Find and close running processes matching app name."""
    name_clean = app_name.strip().lower()
    target = APP_ALIASES.get(name_clean, name_clean)
    if target.endswith(".exe"):
        target_stem = target[:-4].lower()
    else:
        target_stem = target.lower()

    closed_pids = []
    errors = []

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower()
            if target_stem in pname:
                proc.terminate()
                closed_pids.append(proc.info["pid"])
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            errors.append(str(e))

    if not closed_pids:
        return ToolResult(
            success=False,
            output="",
            error=f"No active processes found matching '{app_name}'.",
        )

    # Allow brief window for graceful termination
    gone, alive = psutil.wait_procs(
        [psutil.Process(p) for p in closed_pids if psutil.pid_exists(p)],
        timeout=1.5,
    )
    for p in alive:
        try:
            p.kill()
        except Exception:
            pass

    return ToolResult(
        success=True,
        output=f"Successfully closed {len(closed_pids)} process(es) for '{app_name}' (PIDs: {closed_pids}).",
        data={"app_name": app_name, "pids": closed_pids},
    )

