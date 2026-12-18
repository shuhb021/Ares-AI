"""Intelligent multi-step thinking, evaluation, and task execution engine for Ares."""

import json
import re
import time
from typing import Any, Callable, Generator, Optional
import torch

from ares.hands.security import SecurityController
from ares.hands.tools import ToolRegistry
from ares.hands.types import PermissionLevel


ARES_AGENT_SYSTEM_PROMPT = """You are Ares, an autonomous local Windows AI assistant, researcher, and software engineer with full control over this PC and access to the internet.

Core Capabilities & Tools:
1. THINK & EVALUATE: Before acting or answering, briefly think inside <think>...</think> tags to analyze the user's question, plan steps, and critically evaluate tool outputs (verify facts from web results, verify code execution stdout/errors).
2. EXPLORE THE INTERNET:
   - Use web_search(query) to find up-to-date information, documentation, libraries, or answers.
   - Use fetch_webpage(url) to read full articles, docs, GitHub files, or API responses and inspect links.
   - Use open_url(url) only when the user wants a webpage opened visually in their browser.
   - Evaluate the retrieved evidence before answering.
3. CODE & CONTROL PC:
   - Inspect projects using list_files, search_files, search_code, and read_file.
   - Write and edit code using create_file, patch_file, and edit_file.
   - Run Python code/scripts with run_python and shell/git/test commands with execute_terminal_command.
   - After creating or editing code, ALWAYS run it with run_python or execute_terminal_command to verify the real output before answering.
4. CRITICAL EXECUTION RULE:
   - NEVER write ```bash code blocks or say "Please wait while I execute..." instead of running a tool. Always invoke the actual tool call!
   - Never run Linux-only commands like 'chromium-browser' on Windows.
   - Use simple relative filenames (like 'app.py') or real existing paths; never invent placeholder paths like 'YourUsername'.
"""

MAX_TOOL_RESPONSE_CHARS = 4500


class AgentEngine:
    """Executes multi-step reasoning, web exploration, coding, and desktop tasks."""

    def __init__(
        self,
        model,
        tokenizer,
        registry: Optional[ToolRegistry] = None,
        security: Optional[SecurityController] = None,
        max_steps: int = 15,
        max_tokens: int = 1024,
        on_action: Optional[Callable[[str, str], None]] = None,
    ):
        self.model = model
        self.tokenizer = tokenizer
        self.registry = registry or ToolRegistry()
        self.security = security or SecurityController()
        self.max_steps = max_steps
        self.max_tokens = max_tokens
        self.on_action = on_action  # callback(tool_name, description) for voice/UI updates

    def extract_thoughts(self, text: str) -> str:
        """Extract internal reasoning from <think>...</think> or pre-tool commentary."""
        think_matches = re.findall(r"<think>(.*?)</think>", text, flags=re.DOTALL)
        if think_matches:
            combined = " ".join(m.strip() for m in think_matches if m.strip())
            return re.sub(r"\s+", " ", combined)[:300]

        # If model wrote a brief thought before <tool_call>, surface it cleanly
        if "<tool_call>" in text:
            prefix = text.split("<tool_call>", 1)[0].strip()
            prefix = re.sub(r"```.*?```", "", prefix, flags=re.DOTALL).strip()
            if prefix:
                return re.sub(r"\s+", " ", prefix)[:300]
        return ""

    def extract_tool_calls(self, text: str) -> list[tuple[str, dict[str, Any]]]:
        """Extract tool calls from LLM output (handles XML tags, markdown JSON, and raw JSON)."""
        calls: list[tuple[str, dict[str, Any]]] = []
        clean_text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)

        # 1. Official Qwen XML tag format: <tool_call>{"name": ..., "arguments": ...}</tool_call>
        xml_matches = re.findall(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", clean_text, re.DOTALL)
        for match in xml_matches:
            try:
                data = json.loads(match.strip())
                if isinstance(data, dict) and "name" in data:
                    args = data.get("arguments", {})
                    calls.append((data["name"], args if isinstance(args, dict) else {}))
            except Exception:
                pass

        if calls:
            return calls

        # 2. Markdown code block fallback ```json ... ```
        block_matches = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", clean_text, re.DOTALL)
        for match in block_matches:
            try:
                data = json.loads(match.strip())
                if isinstance(data, dict) and "name" in data:
                    args = data.get("arguments", {})
                    calls.append((data["name"], args if isinstance(args, dict) else {}))
            except Exception:
                pass

        if calls:
            return calls

        # 3. Inline JSON object with registered tool name
        for tool in self.registry.list_tools():
            if f'"{tool.name}"' in clean_text or f"'{tool.name}'" in clean_text:
                m = re.search(r"\{[^{}]*\"name\"\s*:\s*\"" + re.escape(tool.name) + r"\"[^{}]*\}", clean_text)
                if m:
                    try:
                        data = json.loads(m.group(0))
                        args = data.get("arguments", {})
                        calls.append((data["name"], args if isinstance(args, dict) else {}))
                        break
                    except Exception:
                        pass

        return calls

    def clean_assistant_response(self, text: str) -> str:
        """Strip internal reasoning and tool call markup to leave clean spoken/readable prose."""
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        cleaned = re.sub(r"<tool_call>.*?</tool_call>", "", cleaned, flags=re.DOTALL)
        cleaned = re.sub(r"<tool_response>.*?</tool_response>", "", cleaned, flags=re.DOTALL)
        return cleaned.strip()

    def run_step(
        self,
        messages: list[dict[str, Any]],
        max_tokens: Optional[int] = None,
        enable_tools: bool = True,
    ) -> str:
        """Perform a single LLM forward pass with tools optionally enabled."""
        tools = self.registry.get_qwen_schemas() if enable_tools else None
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tools=tools,
            tokenize=False,
            add_generation_prompt=True,
        )

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=max_tokens or self.max_tokens,
                temperature=0.25,
                top_p=0.9,
                do_sample=True,
                pad_token_id=self.tokenizer.pad_token_id,
            )

        new_tokens = output_ids[0][len(inputs.input_ids[0]):]
        return self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

    def _format_tool_args_preview(self, args: dict[str, Any]) -> str:
        parts = []
        for k, v in args.items():
            s = repr(v)
            if len(s) > 60:
                s = s[:57] + "...'"
            parts.append(f"{k}={s}")
        return ", ".join(parts)

    def _looks_like_unfinished_action(self, text: str) -> bool:
        """Detect when the model describes running a next command instead of invoking a tool."""
        lower = text.lower()
        markers = (
            "please wait while i execute",
            "now let's run",
            "let's run this",
            "i will use the following command",
            "i will run the script",
            "let me execute",
            "```bash\npython",
            "```powershell\npython",
        )
        return any(m in lower for m in markers)

    def execute_task(
        self,
        instruction: str,
        conversation_history: Optional[list[dict[str, str]]] = None,
        yield_progress: bool = True,
    ) -> Generator[str, None, str]:
        """Execute a user instruction with autonomous thinking, tool calls, and evaluation.

        Yields intermediate status/thought updates, returns final assistant response text.
        """
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": ARES_AGENT_SYSTEM_PROMPT}
        ]

        if conversation_history:
            messages.extend(conversation_history[-6:])

        messages.append({"role": "user", "content": instruction})

        final_response = ""
        step_count = 0
        nudge_count = 0

        while step_count < self.max_steps:
            step_count += 1
            llm_output = self.run_step(messages, enable_tools=True)

            thought = self.extract_thoughts(llm_output)
            if thought and yield_progress:
                yield f"[Thought] {thought}"

            tool_calls = self.extract_tool_calls(llm_output)

            # No tools called -> check if model simulated a command instead of executing it
            if not tool_calls:
                if nudge_count < 2 and step_count < self.max_steps - 1 and self._looks_like_unfinished_action(llm_output):
                    nudge_count += 1
                    messages.append({"role": "assistant", "content": llm_output})
                    messages.append({
                        "role": "user",
                        "content": "Execute that command now by emitting a real tool call (like run_python or execute_terminal_command). Do not tell me to wait.",
                    })
                    continue

                final_response = self.clean_assistant_response(llm_output)
                if not final_response:
                    final_response = llm_output
                break

            # Process each tool call sequentially
            for tool_name, args in tool_calls:
                tool_def = self.registry.get(tool_name)
                default_level = tool_def.permission_level if tool_def else PermissionLevel.LEVEL_2_MODIFY

                # 1. Security Evaluation
                decision = self.security.evaluate(tool_name, args, default_level)

                if not decision.allowed:
                    error_msg = f"Security Policy Block: {decision.reason}"
                    if yield_progress:
                        yield f"Blocked {tool_name}: {decision.reason}"
                    self.security.log_audit(tool_name, args, decision, approved=False)
                    messages.append({
                        "role": "assistant",
                        "content": f"<tool_call>\n{json.dumps({'name': tool_name, 'arguments': args})}\n</tool_call>",
                    })
                    messages.append({
                        "role": "user",
                        "content": f"<tool_response>\n{json.dumps({'error': error_msg})}\n</tool_response>",
                    })
                    continue

                # 2. Confirmation Check
                if decision.requires_confirmation:
                    if yield_progress:
                        yield f"Requesting authorization for {tool_name}..."
                    approved = self.security.request_confirmation(tool_name, args, decision)
                    if not approved:
                        if yield_progress:
                            yield f"Action '{tool_name}' rejected by user."
                        self.security.log_audit(tool_name, args, decision, approved=False)
                        messages.append({
                            "role": "assistant",
                            "content": f"<tool_call>\n{json.dumps({'name': tool_name, 'arguments': args})}\n</tool_call>",
                        })
                        messages.append({
                            "role": "user",
                            "content": f"<tool_response>\n{json.dumps({'error': 'Action declined by user.'})}\n</tool_response>",
                        })
                        continue

                # 3. Execution Notification
                args_preview = self._format_tool_args_preview(args)
                status_text = f"Executing: {tool_name}({args_preview})"
                if self.on_action:
                    self.on_action(tool_name, status_text)
                if yield_progress:
                    yield status_text

                # 4. Execute Tool
                result = self.registry.execute(tool_name, args)
                self.security.log_audit(tool_name, args, decision, approved=True, result=result)

                # 5. Append Tool Call & Bounded Tool Response to Context
                messages.append({
                    "role": "assistant",
                    "content": f"<tool_call>\n{json.dumps({'name': tool_name, 'arguments': args})}\n</tool_call>",
                })

                bounded_output = result.output
                if len(bounded_output) > MAX_TOOL_RESPONSE_CHARS:
                    bounded_output = (
                        bounded_output[:MAX_TOOL_RESPONSE_CHARS]
                        + f"\n... [Truncated at {MAX_TOOL_RESPONSE_CHARS} chars]"
                    )

                resp_payload: dict[str, Any] = {"success": result.success, "output": bounded_output}
                if result.error:
                    resp_payload["error"] = result.error[:1500]

                messages.append({
                    "role": "user",
                    "content": f"<tool_response>\n{json.dumps(resp_payload)}\n</tool_response>",
                })

                time.sleep(0.15)

        # If max_steps reached before producing prose answer, synthesize final summary
        if not final_response:
            messages.append({
                "role": "user",
                "content": "Summarize what you found and accomplished based on all tool results above, and give the final answer clearly.",
            })
            synthesis = self.run_step(messages, enable_tools=False)
            final_response = self.clean_assistant_response(synthesis) or "I have completed the requested actions."

        return final_response
