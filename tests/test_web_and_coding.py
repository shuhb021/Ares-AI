"""Unit tests for Ares internet exploration, PC coding tools, Full Hand mode, and reasoning parsing."""

from pathlib import Path
import shutil
import unittest
from unittest.mock import patch, MagicMock

from ares.hands.agent import AgentEngine
from ares.hands.security import SecurityController
from ares.hands.tools import ToolRegistry
from ares.hands.types import PermissionLevel


class TestWebAndCodingTools(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.scratch = Path("tests_coding_scratch")
        self.scratch.mkdir(exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.scratch, ignore_errors=True)

    def test_new_tools_registered(self):
        tools = {t.name for t in self.registry.list_tools()}
        expected = {
            "web_search",
            "fetch_webpage",
            "download_file",
            "open_url",
            "search_code",
            "patch_file",
            "run_python",
        }
        self.assertTrue(expected.issubset(tools), f"Missing: {expected - tools}")

    def test_coding_file_workflow(self):
        script = self.scratch / "calc.py"
        # 1. Create script with intentional bug
        c_res = self.registry.execute(
            "create_file",
            {
                "path": str(script),
                "content": "def add(a, b):\n    return a - b\n\nprint('SUM=', add(2, 3))\n",
            },
        )
        self.assertTrue(c_res.success)

        # 2. Search inside code
        s_res = self.registry.execute(
            "search_code",
            {"query": "def add", "path": str(self.scratch), "file_pattern": "*.py"},
        )
        self.assertTrue(s_res.success)
        self.assertIn("calc.py:1:", s_res.output)

        # 3. Read with line numbers
        r_res = self.registry.execute(
            "read_file",
            {"path": str(script), "start_line": 1, "end_line": 2, "line_numbers": True},
        )
        self.assertTrue(r_res.success)
        self.assertIn("1: def add(a, b):", r_res.output)

        # 4. Patch bug
        p_res = self.registry.execute(
            "patch_file",
            {"path": str(script), "target": "return a - b", "replacement": "return a + b"},
        )
        self.assertTrue(p_res.success)

        # 5. Execute Python script and verify fixed output
        run_res = self.registry.execute("run_python", {"script_path": str(script)})
        self.assertTrue(run_res.success)
        self.assertIn("SUM= 5", run_res.output)

    def test_run_python_inline_and_terminal_cwd(self):
        res = self.registry.execute("run_python", {"code": "print(6 * 7)"})
        self.assertTrue(res.success)
        self.assertEqual(res.output.strip(), "42")

        term_res = self.registry.execute(
            "execute_terminal_command",
            {"command": "echo hello_cwd", "cwd": str(self.scratch)},
        )
        self.assertTrue(term_res.success)
        self.assertIn("hello_cwd", term_res.output)

    def test_full_hand_security_mode(self):
        sec_full = SecurityController(audit_log_path="logs/test_audit.log", full_autonomy=True)

        # Coding and general non-destructive commands run without blocking
        d_cmd = sec_full.evaluate("execute_terminal_command", {"command": "pytest -q"}, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(d_cmd.allowed)
        self.assertFalse(d_cmd.requires_confirmation)

        d_del = sec_full.evaluate("delete_file", {"path": "temp_note.txt"}, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(d_del.allowed)
        self.assertFalse(d_del.requires_confirmation)

        # Protected OS folders remain blocked even in Full Hand mode
        d_sys = sec_full.evaluate("delete_file", {"path": r"C:\Windows\System32\cmd.exe"}, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertFalse(d_sys.allowed)

        # Destructive disk commands still require confirmation
        level, needs_confirm, _ = sec_full.validate_terminal_command("format C:")
        self.assertEqual(level, PermissionLevel.LEVEL_3_HIGH_RISK)
        self.assertTrue(needs_confirm)

    def test_fetch_webpage_mocked_and_extract_thoughts(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.url = "https://example.com/docs"
        mock_resp.headers = {"Content-Type": "text/html; charset=utf-8"}
        mock_resp.text = (
            "<html><head><title>Example Docs</title></head>"
            "<body><main><h1>Welcome</h1><p>Python guide.</p>"
            "<a href='/next'>Next Page</a></main></body></html>"
        )

        with patch("ares.hands.web.requests.get", return_value=mock_resp):
            res = self.registry.execute("fetch_webpage", {"url": "https://example.com/docs"})

        self.assertTrue(res.success)
        self.assertIn("Title: Example Docs", res.output)
        self.assertIn("Python guide.", res.output)
        self.assertIn("https://example.com/next", res.output)

        # AgentEngine thought extraction & response cleaning
        engine = AgentEngine(model=None, tokenizer=None, registry=self.registry)
        sample = "<think>First search docs, then answer.</think>\nHere is your answer."
        self.assertEqual(engine.extract_thoughts(sample), "First search docs, then answer.")
        self.assertEqual(engine.clean_assistant_response(sample), "Here is your answer.")


if __name__ == "__main__":
    unittest.main()
