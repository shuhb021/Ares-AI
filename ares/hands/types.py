"""Data types and schemas for Ares Hands (Desktop Control & Autonomous Execution)."""

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Optional


class PermissionLevel(IntEnum):
    """Three-tier security classification."""

    LEVEL_1_SAFE = 1          # Read-only, inspection, app launching
    LEVEL_2_MODIFY = 2        # File modification, GUI input (typing, clicking)
    LEVEL_3_HIGH_RISK = 3     # Deletion, arbitrary terminal execution, system alterations


@dataclass
class ToolResult:
    """Standardized output returned by every tool in Ares Hands."""

    success: bool
    output: str
    error: Optional[str] = None
    data: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        res = {"success": self.success, "output": self.output}
        if self.error:
            res["error"] = self.error
        if self.data:
            res["data"] = self.data
        return res

    def __str__(self) -> str:
        if self.success:
            return self.output or "Success"
        return f"Error: {self.error or self.output or 'Unknown error'}"


@dataclass
class ToolDefinition:
    """Metadata and execution pointer for a registered tool."""

    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., ToolResult]
    permission_level: PermissionLevel = PermissionLevel.LEVEL_1_SAFE

    def to_qwen_schema(self) -> dict[str, Any]:
        """Convert into standard OpenAI / Qwen function call definition."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class PermissionDecision:
    """Result of a security controller policy evaluation."""

    allowed: bool
    level: PermissionLevel
    reason: str
    requires_confirmation: bool = False

