"""Ares Hands: System Control & Autonomous Execution Layer for Windows."""

from ares.hands.agent import AgentEngine, ARES_AGENT_SYSTEM_PROMPT
from ares.hands.security import SecurityController
from ares.hands.tools import ToolRegistry
from ares.hands.types import PermissionDecision, PermissionLevel, ToolDefinition, ToolResult

__all__ = [
    "AgentEngine",
    "SecurityController",
    "ToolRegistry",
    "ToolResult",
    "ToolDefinition",
    "PermissionLevel",
    "PermissionDecision",
    "ARES_AGENT_SYSTEM_PROMPT",
]

