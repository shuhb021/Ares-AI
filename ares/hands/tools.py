"""Tool Registry connecting Ares Hands capabilities to Qwen function definitions."""

from typing import Any, Callable, Optional

from ares.hands.apps import close_application, open_application, open_url
from ares.hands.files import (
    create_file,
    delete_file,
    edit_file,
    list_files,
    move_file,
    patch_file,
    read_file,
    search_code,
    search_files,
)
from ares.hands.gui import (
    get_active_window,
    list_windows,
    mouse_click,
    mouse_move,
    mouse_scroll,
    press_key,
    take_screenshot,
    type_text,
)
from ares.hands.system import get_running_processes, get_system_status
from ares.hands.terminal import execute_terminal_command, run_python
from ares.hands.types import PermissionLevel, ToolDefinition, ToolResult
from ares.hands.web import download_file, fetch_webpage, web_search


class ToolRegistry:
    """Manages available tools, function calling schemas, and dispatch."""

    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}
        self._register_default_tools()

    def register(self, tool: ToolDefinition):
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def get_qwen_schemas(self) -> list[dict[str, Any]]:
        """Return function calling schema list formatted for Qwen."""
        return [tool.to_qwen_schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        """Directly invoke a tool by name."""
        tool = self.get(name)
        if not tool:
            return ToolResult(
                success=False,
                output="",
                error=f"Tool '{name}' is not registered in Ares Hands.",
            )
        try:
            return tool.func(**arguments)
        except TypeError as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Invalid arguments for tool '{name}': {e}",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Tool '{name}' execution raised exception: {e}",
            )

    def _register_default_tools(self):
        # 1. Applications & Web
        self.register(ToolDefinition(
            name="open_url",
            description="Open any website URL, YouTube, or web search in the default web browser (e.g. 'https://www.youtube.com', 'google.com', 'github.com'). Use this whenever the user wants to open YouTube, browse a site, or search the web.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Website URL or search query to open, e.g. 'https://www.youtube.com' or 'youtube.com'"}
                },
                "required": ["url"],
            },
            func=open_url,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="open_application",
            description="Launch a Windows application by name or common alias (e.g. notepad, chrome, vscode, calc, explorer, settings). Can also pass optional arguments or URL.",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "Name or alias of application to open (e.g. chrome, notepad, vscode)"},
                    "arguments": {"type": "string", "description": "Optional arguments or URL to pass (e.g. 'https://www.youtube.com')"}
                },
                "required": ["app_name"],
            },
            func=open_application,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="close_application",
            description="Close running instances of an application by name or executable stem.",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "Name of application to close (e.g. notepad, chrome)"}
                },
                "required": ["app_name"],
            },
            func=close_application,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        # 2. Window and Screen Inspection
        self.register(ToolDefinition(
            name="get_active_window",
            description="Inspect the currently active desktop window title and geometry coordinates.",
            parameters={"type": "object", "properties": {}},
            func=get_active_window,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="list_windows",
            description="List all currently open and visible application windows on the desktop.",
            parameters={
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Max windows to return", "default": 15}
                },
            },
            func=list_windows,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="take_screenshot",
            description="Capture the current desktop screen and save to disk.",
            parameters={
                "type": "object",
                "properties": {
                    "output_path": {"type": "string", "description": "Optional file path or filename to save image"}
                },
            },
            func=take_screenshot,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        # 3. Mouse & Keyboard Automation
        self.register(ToolDefinition(
            name="mouse_click",
            description="Move mouse cursor to (x, y) coordinates and perform a click.",
            parameters={
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "description": "Horizontal pixel coordinate"},
                    "y": {"type": "integer", "description": "Vertical pixel coordinate"},
                    "button": {"type": "string", "enum": ["left", "right", "middle"], "default": "left"},
                    "double": {"type": "boolean", "default": False, "description": "Double click"},
                },
                "required": ["x", "y"],
            },
            func=mouse_click,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="mouse_move",
            description="Move mouse cursor to (x, y) coordinates without clicking.",
            parameters={
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "description": "X coordinate"},
                    "y": {"type": "integer", "description": "Y coordinate"},
                },
                "required": ["x", "y"],
            },
            func=mouse_move,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="mouse_scroll",
            description="Scroll mouse wheel vertically.",
            parameters={
                "type": "object",
                "properties": {
                    "clicks": {"type": "integer", "description": "Scroll amount (positive = up, negative = down)"}
                },
                "required": ["clicks"],
            },
            func=mouse_scroll,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="type_text",
            description="Type or paste text into the active element or input field.",
            parameters={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text content to type"},
                    "paste": {"type": "boolean", "default": True, "description": "Use clipboard paste for unicode and fast entry"},
                },
                "required": ["text"],
            },
            func=type_text,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="press_key",
            description="Press a keyboard key or hotkey combination (e.g. 'enter', 'tab', 'esc', 'ctrl+c', 'win+r', 'alt+tab', 'ctrl+s').",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Key or hotkey string separated by +"}
                },
                "required": ["key"],
            },
            func=press_key,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        # 4. File Management
        self.register(ToolDefinition(
            name="list_files",
            description="List directory files, sizes, and timestamps.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "default": ".", "description": "Target folder path"}
                },
            },
            func=list_files,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="search_files",
            description="Recursively search for files matching a pattern or name within a folder.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search term or glob pattern"},
                    "path": {"type": "string", "default": ".", "description": "Starting directory"},
                },
                "required": ["query"],
            },
            func=search_files,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="search_code",
            description="Search for text or regex patterns inside code/text files with file paths and line numbers.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text or regex pattern to find"},
                    "path": {"type": "string", "default": ".", "description": "Folder or file path"},
                    "file_pattern": {"type": "string", "default": "*", "description": "Filename glob filter, e.g. '*.py'"},
                    "regex": {"type": "boolean", "default": False, "description": "Treat query as regex"},
                },
                "required": ["query"],
            },
            func=search_code,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="read_file",
            description="Read text or code contents of a file, optionally by line range.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file to read"},
                    "start_line": {"type": "integer", "description": "Optional starting line number (1-indexed)"},
                    "end_line": {"type": "integer", "description": "Optional ending line number"},
                    "line_numbers": {"type": "boolean", "default": False, "description": "Prefix lines with line numbers"},
                },
                "required": ["path"],
            },
            func=read_file,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="create_file",
            description="Create a new file with text or source code content.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Destination file path"},
                    "content": {"type": "string", "default": "", "description": "Text or code to write into the file"},
                },
                "required": ["path"],
            },
            func=create_file,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="patch_file",
            description="Edit a specific code or text snippet in an existing file by replacing exact target text.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to existing file"},
                    "target": {"type": "string", "description": "Exact existing text snippet to replace"},
                    "replacement": {"type": "string", "description": "New replacement text"},
                    "replace_all": {"type": "boolean", "default": False, "description": "Replace all occurrences"},
                },
                "required": ["path", "target", "replacement"],
            },
            func=patch_file,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="edit_file",
            description="Update an existing file (overwrite or append).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to file"},
                    "content": {"type": "string", "description": "New content"},
                    "mode": {"type": "string", "enum": ["overwrite", "append"], "default": "overwrite"},
                },
                "required": ["path", "content"],
            },
            func=edit_file,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="move_file",
            description="Move or rename a file or folder.",
            parameters={
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Current file path"},
                    "destination": {"type": "string", "description": "Target file path"},
                },
                "required": ["source", "destination"],
            },
            func=move_file,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="delete_file",
            description="Permanently delete a file or directory (High Risk).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to delete"}
                },
                "required": ["path"],
            },
            func=delete_file,
            permission_level=PermissionLevel.LEVEL_3_HIGH_RISK,
        ))

        # 5. System Status
        self.register(ToolDefinition(
            name="get_system_status",
            description="Check CPU, RAM, GPU, disk space, and battery status.",
            parameters={"type": "object", "properties": {}},
            func=get_system_status,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="get_running_processes",
            description="List top running desktop processes by memory and CPU usage.",
            parameters={
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "default": 15, "description": "Max processes to list"}
                },
            },
            func=get_running_processes,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        # 6. Terminal & Python Code Execution
        self.register(ToolDefinition(
            name="run_python",
            description="Execute Python code or run a .py script file on this PC and return stdout, stderr, and exit status.",
            parameters={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "default": "", "description": "Inline Python code to run"},
                    "script_path": {"type": "string", "default": "", "description": "Path to a .py script to run"},
                    "args": {"type": "string", "default": "", "description": "Optional CLI arguments for script"},
                    "cwd": {"type": "string", "default": ".", "description": "Working directory"},
                    "timeout": {"type": "integer", "default": 30, "description": "Timeout in seconds"},
                },
            },
            func=run_python,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

        self.register(ToolDefinition(
            name="execute_terminal_command",
            description="Execute a PowerShell or CMD command on Windows (coding, git, tests, packages, system commands).",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to run"},
                    "shell": {"type": "string", "enum": ["powershell", "cmd"], "default": "powershell"},
                    "cwd": {"type": "string", "default": ".", "description": "Working directory path"},
                    "timeout": {"type": "integer", "default": 60, "description": "Timeout in seconds"},
                },
                "required": ["command"],
            },
            func=execute_terminal_command,
            permission_level=PermissionLevel.LEVEL_3_HIGH_RISK,
        ))

        # 7. Internet Exploration & Research
        self.register(ToolDefinition(
            name="web_search",
            description="Search the internet for answers, latest info, docs, coding help, or news. Returns titles, URLs, and summaries.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "default": 6, "description": "Number of results (1-12)"},
                    "topic": {"type": "string", "enum": ["general", "news"], "default": "general"},
                },
                "required": ["query"],
            },
            func=web_search,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="fetch_webpage",
            description="Fetch and read the text content and links of any webpage, documentation page, API JSON, or raw file URL.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "HTTP/HTTPS URL to read"},
                    "max_chars": {"type": "integer", "default": 8000, "description": "Max characters to return"},
                    "include_links": {"type": "boolean", "default": True, "description": "Include extracted page links"},
                },
                "required": ["url"],
            },
            func=fetch_webpage,
            permission_level=PermissionLevel.LEVEL_1_SAFE,
        ))

        self.register(ToolDefinition(
            name="download_file",
            description="Download a file from an internet URL and save it to disk.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Direct download URL"},
                    "destination": {"type": "string", "description": "Local file path to save"},
                },
                "required": ["url", "destination"],
            },
            func=download_file,
            permission_level=PermissionLevel.LEVEL_2_MODIFY,
        ))

