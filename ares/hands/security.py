"""Security, permission verification, and audit logging for Ares Hands."""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Callable, Optional

from ares.hands.types import PermissionDecision, PermissionLevel, ToolResult


# Critical Windows system paths that must never be altered or deleted
RESTRICTED_SYSTEM_PATHS = [
    re.compile(r"^[a-zA-Z]:\\Windows(\\.*)?$", re.IGNORECASE),
    re.compile(r"^[a-zA-Z]:\\Program Files(\\.*)?$", re.IGNORECASE),
    re.compile(r"^[a-zA-Z]:\\Program Files \(x86\)(\\.*)?$", re.IGNORECASE),
    re.compile(r"^[a-zA-Z]:\\Recovery(\\.*)?$", re.IGNORECASE),
    re.compile(r"^[a-zA-Z]:\\System Volume Information(\\.*)?$", re.IGNORECASE),
    re.compile(r"^[a-zA-Z]:\\Boot(\\.*)?$", re.IGNORECASE),
]

# Patterns considered high-risk / dangerous in terminal commands
DANGEROUS_CMD_PATTERNS = [
    re.compile(r"\bformat\b", re.IGNORECASE),
    re.compile(r"\bdiskpart\b", re.IGNORECASE),
    re.compile(r"\brmdir\s+/[sS]", re.IGNORECASE),
    re.compile(r"\bdel\s+/[fF]\s+/[sS]", re.IGNORECASE),
    re.compile(r"\breg\s+delete\b", re.IGNORECASE),
    re.compile(r"\bshutdown\b", re.IGNORECASE),
    re.compile(r"\brestart-computer\b", re.IGNORECASE),
    re.compile(r"\bstop-computer\b", re.IGNORECASE),
    re.compile(r"\bRemove-Item\s+.*-Recurse\s+.*-Force\b", re.IGNORECASE),
]

# Whitelist of inherently safe read-only terminal commands
SAFE_COMMAND_PREFIXES = {
    "dir", "echo", "where", "whoami", "hostname", "ver", "vol",
    "ipconfig", "ping", "systeminfo", "tasklist", "netstat",
    "git status", "git log", "git branch", "git diff",
    "python --version", "python -V", "pip list", "pip show",
    "node -v", "npm -v", "cargo --version", "tree", "pwd", "ls"
}

# Standard developer / coding command prefixes (Level 2: auto-approved in coding mode)
CODING_COMMAND_PREFIXES = (
    "python ", "python3 ", "py ", "pytest", "unittest", "pip ", "uv ",
    "node ", "npm ", "npx ", "yarn ", "pnpm ", "git ",
    "javac ", "java ", "gcc ", "g++ ", "clang ", "cargo ", "rustc ",
    "go ", "dotnet ", "mkdir ", "md ", "type ", "findstr ",
    "ruff ", "flake8 ", "mypy ", "black ", "code ",
)


class SecurityController:
    """Enforces 3-tier permissions, command validation, and audit tracking."""

    def __init__(
        self,
        audit_log_path: Path | str = "logs/ares_audit.log",
        auto_confirm_level2: bool = True,
        full_autonomy: bool = False,
        confirmation_callback: Optional[Callable[[str, PermissionLevel], bool]] = None,
    ):
        self.audit_log_path = Path(audit_log_path)
        self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        self.auto_confirm_level2 = auto_confirm_level2
        self.full_autonomy = full_autonomy
        self.confirmation_callback = confirmation_callback

        self._logger = logging.getLogger("ares.security")
        if not self._logger.handlers:
            handler = logging.FileHandler(self.audit_log_path, encoding="utf-8")
            formatter = logging.Formatter(
                '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "message": %(message)s}'
            )
            handler.setFormatter(formatter)
            self._logger.addHandler(handler)
            self._logger.setLevel(logging.INFO)

    def is_restricted_path(self, target_path: str | Path) -> bool:
        """Check if path targets protected system directories."""
        resolved = str(Path(target_path).resolve())
        for pattern in RESTRICTED_SYSTEM_PATHS:
            if pattern.match(resolved):
                return True
        return False

    def validate_terminal_command(self, command: str) -> tuple[PermissionLevel, bool, str]:
        """Classify terminal command safety."""
        cmd_clean = command.strip()

        # Check dangerous patterns
        for pattern in DANGEROUS_CMD_PATTERNS:
            if pattern.search(cmd_clean):
                return (
                    PermissionLevel.LEVEL_3_HIGH_RISK,
                    True,
                    f"Command contains restricted pattern '{pattern.pattern}'",
                )

        # Check safe command prefixes
        cmd_lower = cmd_clean.lower()
        for safe_prefix in SAFE_COMMAND_PREFIXES:
            if cmd_lower == safe_prefix or cmd_lower.startswith(safe_prefix + " "):
                return PermissionLevel.LEVEL_1_SAFE, False, "Safe read-only command"

        # Check standard developer/coding commands
        for dev_prefix in CODING_COMMAND_PREFIXES:
            if cmd_lower == dev_prefix.strip() or cmd_lower.startswith(dev_prefix):
                return (
                    PermissionLevel.LEVEL_2_MODIFY,
                    not (self.auto_confirm_level2 or self.full_autonomy),
                    "Developer/coding command",
                )

        # General command execution is Level 3 (auto-approved only if full_autonomy is active)
        return (
            PermissionLevel.LEVEL_3_HIGH_RISK,
            not self.full_autonomy,
            "Full Hand autonomous execution" if self.full_autonomy else "General terminal execution requires explicit user authorization",
        )

    def evaluate(self, tool_name: str, arguments: dict[str, Any], default_level: PermissionLevel) -> PermissionDecision:
        """Evaluate an action against security rules and determine required authorization."""
        # 1. Path validations (Always guard protected Windows OS directories)
        for path_key in ("path", "source", "destination", "output_path", "filename", "script_path", "cwd"):
            if path_key in arguments and arguments[path_key]:
                path_val = str(arguments[path_key])
                if self.is_restricted_path(path_val):
                    return PermissionDecision(
                        allowed=False,
                        level=PermissionLevel.LEVEL_3_HIGH_RISK,
                        reason=f"Access denied: Path '{path_val}' is a protected Windows system location.",
                        requires_confirmation=False,
                    )

        # 2. Tool-specific evaluations
        if tool_name == "execute_terminal_command":
            cmd = arguments.get("command", "")
            level, needs_confirm, reason = self.validate_terminal_command(cmd)
            return PermissionDecision(
                allowed=True,
                level=level,
                reason=reason,
                requires_confirmation=needs_confirm,
            )

        if tool_name == "run_python":
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.LEVEL_2_MODIFY,
                reason="Python code execution",
                requires_confirmation=not (self.auto_confirm_level2 or self.full_autonomy),
            )

        if tool_name == "delete_file":
            target = arguments.get("path", "")
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.LEVEL_3_HIGH_RISK,
                reason=f"Deleting file '{target}' is permanent and high-risk.",
                requires_confirmation=not self.full_autonomy,
            )

        # 3. Standard Level mappings
        if default_level == PermissionLevel.LEVEL_1_SAFE:
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.LEVEL_1_SAFE,
                reason="Safe operation auto-approved",
                requires_confirmation=False,
            )

        if default_level == PermissionLevel.LEVEL_2_MODIFY:
            return PermissionDecision(
                allowed=True,
                level=PermissionLevel.LEVEL_2_MODIFY,
                reason="System modification action",
                requires_confirmation=not (self.auto_confirm_level2 or self.full_autonomy),
            )

        # Level 3 default
        return PermissionDecision(
            allowed=True,
            level=PermissionLevel.LEVEL_3_HIGH_RISK,
            reason="Full Hand autonomous execution" if self.full_autonomy else "High-risk operation requires explicit confirmation",
            requires_confirmation=not self.full_autonomy,
        )

    def request_confirmation(self, tool_name: str, arguments: dict[str, Any], decision: PermissionDecision) -> bool:
        """Prompt user for confirmation using registered callback or console input."""
        prompt_msg = f"[SECURITY] {decision.level.name}: Tool '{tool_name}' ({decision.reason})\nArguments: {json.dumps(arguments)}"
        if self.confirmation_callback:
            return self.confirmation_callback(prompt_msg, decision.level)

        # Default fallback to CLI prompt
        print(f"\n{'!'*60}\n{prompt_msg}\n{'!'*60}")
        try:
            choice = input("Authorize execution? [y/N]: ").strip().lower()
            return choice in ("y", "yes")
        except (KeyboardInterrupt, EOFError):
            print("\nAction cancelled by user.")
            return False

    def log_audit(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        decision: PermissionDecision,
        approved: bool,
        result: Optional[ToolResult] = None,
    ):
        """Append action entry to the audit log."""
        record = {
            "timestamp": datetime.now().isoformat(),
            "tool": tool_name,
            "arguments": arguments,
            "permission_level": decision.level.name,
            "approved": approved,
            "reason": decision.reason,
            "success": result.success if result else False,
            "result_summary": str(result)[:200] if result else "Not executed",
        }
        self._logger.info(json.dumps(record))

