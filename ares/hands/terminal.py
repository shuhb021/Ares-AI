"""Controlled subprocess terminal and Python code execution for Windows."""

from pathlib import Path
import subprocess
import sys

from ares.hands.files import resolve_target_path
from ares.hands.types import ToolResult

MAX_OUTPUT_CHARS = 8000


def _truncate_output(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [Output truncated at {limit} characters]"


def _format_subprocess_result(proc: subprocess.CompletedProcess) -> ToolResult:
    stdout = _truncate_output((proc.stdout or "").strip())
    stderr = _truncate_output((proc.stderr or "").strip())

    if proc.returncode == 0:
        out_text = stdout if stdout else "(Command finished with code 0 and no output)"
        if stderr and stdout:
            out_text = f"{stdout}\n[stderr]:\n{stderr}"
        elif stderr:
            out_text = stderr
        return ToolResult(
            success=True,
            output=out_text,
            data={"returncode": 0, "stdout": stdout, "stderr": stderr},
        )

    err_msg = stderr if stderr else stdout
    if stdout and stderr:
        err_msg = f"{stderr}\n[stdout]:\n{stdout}"
    return ToolResult(
        success=False,
        output=stdout,
        error=f"Command exited with code {proc.returncode}: {err_msg}",
        data={"returncode": proc.returncode, "stdout": stdout, "stderr": stderr},
    )


def execute_terminal_command(
    command: str,
    shell: str = "powershell",
    timeout: int = 60,
    cwd: str = ".",
) -> ToolResult:
    """Execute a shell command with timeout, working directory, and output capture."""
    cmd_clean = command.strip()
    if not cmd_clean:
        return ToolResult(success=False, output="", error="No command provided.")

    work_dir = resolve_target_path(cwd)
    if not work_dir.exists() or not work_dir.is_dir():
        return ToolResult(success=False, output="", error=f"Invalid working directory: {work_dir}")

    # Automatically translate common Linux browser calls to Windows commands
    lower_cmd = cmd_clean.lower()
    for linux_prefix in ("chromium-browser ", "google-chrome ", "chromium "):
        if lower_cmd.startswith(linux_prefix):
            remainder = cmd_clean[len(linux_prefix):]
            cmd_clean = f"start chrome {remainder}"
            shell = "cmd"
            break
    if lower_cmd in ("chromium-browser", "google-chrome", "chromium"):
        cmd_clean = "start chrome"
        shell = "cmd"

    executable = "powershell.exe" if shell.lower() == "powershell" else "cmd.exe"
    args = (
        [executable, "-NoProfile", "-Command", cmd_clean]
        if shell.lower() == "powershell"
        else [executable, "/c", cmd_clean]
    )

    try:
        proc = subprocess.run(
            args,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=max(1, min(int(timeout), 300)),
            shell=False,
        )
        return _format_subprocess_result(proc)
    except subprocess.TimeoutExpired:
        return ToolResult(
            success=False,
            output="",
            error=f"Execution timed out after {timeout} seconds.",
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Execution failed: {e}")


def run_python(
    code: str = "",
    script_path: str = "",
    args: str = "",
    cwd: str = ".",
    timeout: int = 30,
) -> ToolResult:
    """Run Python code inline or execute a .py script file using the active Python environment."""
    if not code.strip() and not script_path.strip():
        return ToolResult(success=False, output="", error="Provide either 'code' or 'script_path'.")

    work_dir = resolve_target_path(cwd)
    if not work_dir.exists() or not work_dir.is_dir():
        return ToolResult(success=False, output="", error=f"Invalid working directory: {work_dir}")

    cmd = [sys.executable]
    if script_path.strip():
        target = resolve_target_path(script_path)
        if not target.exists():
            return ToolResult(success=False, output="", error=f"Python script not found: {target}")
        cmd.append(str(target))
        if args.strip():
            cmd.extend(args.strip().split())
    else:
        cmd.extend(["-c", code])

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=max(1, min(int(timeout), 300)),
            shell=False,
        )
        return _format_subprocess_result(proc)
    except subprocess.TimeoutExpired:
        return ToolResult(
            success=False,
            output="",
            error=f"Python execution timed out after {timeout} seconds.",
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Python execution failed: {e}")
