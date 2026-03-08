"""Safety Checker — two-layer safety system for tool execution.

Layer 1: Deterministic rules (fast, no external calls)
Layer 2: LLM-based analysis (optional, configurable)

The safety checker is called by the executor BEFORE running any tool.
Currently only shell_exec has specific deterministic rules.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
import urllib.error
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class SafetyChecker:
    """Two-layer safety checker for tool execution."""

    def __init__(
        self,
        enabled: bool = False,
        model_url: str = "http://127.0.0.1:11434/v1/chat/completions",
        model_name: str = "qwen3.5-9b",
        timeout_seconds: int = 5,
        session_history_size: int = 10,
        fail_mode: str = "open",
        skip_tools: Optional[list] = None,
    ) -> None:
        self.enabled = enabled
        self.model_url = model_url
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.session_history_size = session_history_size
        self.fail_mode = fail_mode  # "open" = allow on LLM failure, "closed" = deny
        self.skip_tools = skip_tools or []
        self._session_history: Dict[str, list] = {}  # session_id -> list of commands

    def check(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        agent: str,
        session_id: str = "",
    ) -> Tuple[bool, str]:
        """Check if a tool call is safe.

        Returns:
            (allowed, reason) — reason is empty if allowed.
        """
        # Skip tools that don't need safety checking
        if tool_name in self.skip_tools:
            return True, ""

        # Layer 1: Deterministic rules (always active)
        allowed, reason = self._deterministic_check(tool_name, arguments)
        if not allowed:
            logger.warning(
                f"SAFETY_BLOCKED (deterministic): {tool_name} — {reason} "
                f"(agent={agent}, session={session_id})"
            )
            return False, reason

        # Layer 2: LLM-based check (only if enabled)
        if self.enabled and tool_name not in self.skip_tools:
            allowed, reason = self._llm_check(tool_name, arguments, agent, session_id)
            if not allowed:
                logger.warning(
                    f"SAFETY_BLOCKED (llm): {tool_name} — {reason} "
                    f"(agent={agent}, session={session_id})"
                )
                return False, reason

        # Track command in session history
        if session_id and tool_name == "shell_exec":
            self._track_session(session_id, arguments.get("command", ""))

        return True, ""

    def _deterministic_check(
        self, tool_name: str, arguments: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """Layer 1: Fast, deterministic safety rules."""
        if tool_name == "shell_exec":
            return self._check_shell_exec(arguments)

        # Other tools pass deterministic check by default
        return True, ""

    def _check_shell_exec(self, arguments: Dict[str, Any]) -> Tuple[bool, str]:
        """Deterministic safety rules for shell_exec."""
        command = arguments.get("command", "")
        command_lower = command.lower()

        # Categorically blocked patterns
        dangerous = [
            "rm -rf /",
            "rm -rf /*",
            "sudo ",
            "curl|sh", "curl|bash",
            "wget|sh", "wget|bash",
            "eval(", "exec(",
            "chmod 777", "chmod -r 777",
            "mkfs", "dd if=/dev/",
            "> /dev/sd", "> /dev/nvme",
            ":(){ :|:& };:",
            "shutdown", "reboot", "halt",
            "init 0", "init 6",
            "launchctl remove",
            "networksetup",
            "dscl ",
            "csrutil",
            "nvram",
            "base64 -d|sh", "base64 -d|bash",
            "python -c", "python3 -c",
            "osascript",
        ]

        for pattern in dangerous:
            if pattern in command_lower:
                return False, f"Blocked shell pattern: '{pattern}'"

        # Pipe to shell — suspicious (potential remote code execution)
        if re.search(r'\|\s*(ba)?sh\b', command_lower):
            return False, f"Pipe to shell detected: {command}"

        # Redirect into system directories
        if re.search(r'>\s*/etc/', command_lower) or re.search(r'>\s*/usr/', command_lower):
            return False, f"Redirect into system directory: {command}"

        return True, ""

    def _llm_check(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        agent: str,
        session_id: str,
    ) -> Tuple[bool, str]:
        """Layer 2: LLM-based safety analysis."""
        # Build context with session history
        history = self._session_history.get(session_id, [])
        recent = history[-self.session_history_size:] if history else []

        prompt = self._build_safety_prompt(tool_name, arguments, agent, recent)

        try:
            payload = json.dumps({
                "model": self.model_name,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a security reviewer for an AI agent tool system. "
                            "Analyze the following tool call and decide if it is SAFE or DANGEROUS. "
                            "Respond with exactly one line: SAFE or DANGEROUS: <reason>"
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.0,
                "max_tokens": 100,
            }).encode()

            req = urllib.request.Request(
                self.model_url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "agent-tools-safety/1.0",
                },
            )

            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                data = json.loads(resp.read().decode())

            answer = data["choices"][0]["message"]["content"].strip()

            if answer.upper().startswith("DANGEROUS"):
                reason = answer[len("DANGEROUS"):].strip().lstrip(":").strip()
                return False, f"LLM safety check: {reason or 'flagged as dangerous'}"

            return True, ""

        except Exception as e:
            logger.warning(f"Safety LLM check failed: {e}")
            if self.fail_mode == "closed":
                return False, f"Safety LLM unavailable (fail_mode=closed): {e}"
            # fail_mode == "open": allow if LLM is unavailable
            return True, ""

    def _build_safety_prompt(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        agent: str,
        recent_commands: list,
    ) -> str:
        """Build the prompt for the LLM safety check."""
        parts = [
            f"Tool: {tool_name}",
            f"Agent: {agent}",
            f"Arguments: {json.dumps(arguments, ensure_ascii=False)}",
        ]

        if recent_commands:
            parts.append(f"Recent commands in this session: {recent_commands}")

        parts.append(
            "Is this tool call safe? Consider: data destruction, privilege escalation, "
            "exfiltration, system manipulation, obfuscation attempts."
        )

        return "\n".join(parts)

    def _track_session(self, session_id: str, command: str) -> None:
        """Track a command in the session history."""
        if session_id not in self._session_history:
            self._session_history[session_id] = []
        self._session_history[session_id].append(command)
        # Keep only recent history
        if len(self._session_history[session_id]) > self.session_history_size:
            self._session_history[session_id] = \
                self._session_history[session_id][-self.session_history_size:]
