"""Unit and Integration Tests for Ares Hands (Desktop Control Layer)."""

from pathlib import Path
import unittest

from ares.hands.security import SecurityController
from ares.hands.tools import ToolRegistry
from ares.hands.types import PermissionLevel, ToolResult


class TestAresHands(unittest.TestCase):
    """Test suite for system interaction, tools, and security controller."""

    def setUp(self):
        self.registry = ToolRegistry()
        self.security = SecurityController(audit_log_path="logs/test_audit.log")

    def test_registry_populated(self):
        """Verify all required tools are present."""
        tools = {t.name for t in self.registry.list_tools()}
        required = {
            "open_application",
            "close_application",
            "get_active_window",
            "list_windows",
            "take_screenshot",
            "mouse_click",
            "mouse_move",
            "mouse_scroll",
            "type_text",
            "press_key",
            "list_files",
            "search_files",
            "read_file",
            "create_file",
            "edit_file",
            "move_file",
            "delete_file",
            "get_system_status",
            "get_running_processes",
            "execute_terminal_command",
        }
        self.assertTrue(required.issubset(tools), f"Missing tools: {required - tools}")

    def test_security_levels(self):
        """Verify 3-tier security classification."""
        # Level 1 Safe
        d1 = self.security.evaluate("get_system_status", {}, PermissionLevel.LEVEL_1_SAFE)
        self.assertTrue(d1.allowed)
        self.assertEqual(d1.level, PermissionLevel.LEVEL_1_SAFE)
        self.assertFalse(d1.requires_confirmation)

        # Level 3 High Risk (Delete)
        d3_del = self.security.evaluate("delete_file", {"path": "test.txt"}, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(d3_del.allowed)
        self.assertEqual(d3_del.level, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(d3_del.requires_confirmation)

        # Level 3 Restricted Path (System Windows folder)
        d_sys = self.security.evaluate("delete_file", {"path": r"C:\Windows\System32\cmd.exe"}, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertFalse(d_sys.allowed)  # Explicitly forbidden

    def test_terminal_command_security(self):
        """Verify command filtering and classification."""
        # Safe command
        level, needs_confirm, _ = self.security.validate_terminal_command("ipconfig")
        self.assertEqual(level, PermissionLevel.LEVEL_1_SAFE)
        self.assertFalse(needs_confirm)

        # High risk dangerous command
        level, needs_confirm, _ = self.security.validate_terminal_command("format C:")
        self.assertEqual(level, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(needs_confirm)

    def test_system_status(self):
        """Verify system metrics retrieval."""
        res = self.registry.execute("get_system_status", {})
        self.assertTrue(res.success)
        self.assertIn("CPU:", res.output)
        self.assertIn("RAM:", res.output)
        self.assertIn("cpu_pct", res.data)

    def test_process_list(self):
        """Verify process listing."""
        res = self.registry.execute("get_running_processes", {"limit": 5})
        self.assertTrue(res.success)
        self.assertIn("PID", res.output)
        self.assertGreater(len(res.data["processes"]), 0)

    def test_file_lifecycle(self):
        """Verify file creation, reading, editing, and deletion."""
        test_dir = Path("tests_scratch")
        test_dir.mkdir(exist_ok=True)
        test_file = str(test_dir / "sample.txt")

        # 1. Create
        c_res = self.registry.execute("create_file", {"path": test_file, "content": "Initial Line\n"})
        self.assertTrue(c_res.success)

        # 2. Read
        r_res = self.registry.execute("read_file", {"path": test_file})
        self.assertTrue(r_res.success)
        self.assertEqual(r_res.output, "Initial Line\n")

        # 3. Edit (append)
        e_res = self.registry.execute("edit_file", {"path": test_file, "content": "Second Line\n", "mode": "append"})
        self.assertTrue(e_res.success)

        r_res2 = self.registry.execute("read_file", {"path": test_file})
        self.assertEqual(r_res2.output, "Initial Line\nSecond Line\n")

        # 4. Search
        s_res = self.registry.execute("search_files", {"query": "sample.txt", "path": str(test_dir)})
        self.assertTrue(s_res.success)
        self.assertIn("sample.txt", s_res.output)

        # 5. Delete
        d_res = self.registry.execute("delete_file", {"path": test_file})
        self.assertTrue(d_res.success)
        self.assertFalse(Path(test_file).exists())

        # Cleanup scratch dir
        test_dir.rmdir()

    def test_screenshot_handling(self):
        """Verify screenshot capture returns structured ToolResult."""
        test_path = "screenshots/test_capture.png"
        res = self.registry.execute("take_screenshot", {"output_path": test_path})
        self.assertIsInstance(res, ToolResult)
        if res.success:
            self.assertTrue(Path(test_path).exists())
            self.assertGreater(res.data["width"], 0)
            Path(test_path).unlink(missing_ok=True)
        else:
            # If in non-interactive environment, must report descriptive error
            self.assertIn("desktop session not accessible", res.error.lower())


if __name__ == "__main__":
    unittest.main()
