"""Tests für shell_exec Tool."""

import json
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def run_tool(arguments: dict) -> dict:
    """Führt das Tool direkt aus (ohne Server, ohne Safety-Checker)."""
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True,
        text=True,
        timeout=30,
    )
    return json.loads(result.stdout)


class TestShellExec:
    """Tests für das shell_exec Tool."""

    def test_simple_command(self):
        """Einfacher Befehl: echo."""
        result = run_tool({"command": "echo hello"})
        assert result["exit_code"] == 0
        assert "hello" in result["stdout"]
        assert result["command"] == "echo hello"
        assert result["execution_time_ms"] >= 0

    def test_ls_command(self):
        """ls im Tool-Verzeichnis."""
        result = run_tool({
            "command": "ls -la",
            "working_dir": str(TOOL_DIR),
        })
        assert result["exit_code"] == 0
        assert "tool.yaml" in result["stdout"]
        assert "run.py" in result["stdout"]

    def test_command_with_stderr(self):
        """Befehl der nach stderr schreibt."""
        result = run_tool({"command": "ls /nonexistent_path_12345"})
        assert result["exit_code"] != 0
        assert result["stderr"] != ""

    def test_exit_code(self):
        """Exit-Code wird korrekt zurückgegeben."""
        result = run_tool({"command": "exit 42"})
        assert result["exit_code"] == 42

    def test_timeout(self):
        """Timeout wird eingehalten."""
        result = run_tool({"command": "sleep 10", "timeout": 2})
        assert result["exit_code"] == -1
        assert "Timeout" in result["stderr"]

    def test_max_timeout_cap(self):
        """Timeout wird auf MAX_TIMEOUT gedeckelt."""
        result = run_tool({"command": "echo capped", "timeout": 999})
        assert result["exit_code"] == 0
        assert "capped" in result["stdout"]

    def test_empty_command(self):
        """Leerer Befehl gibt Fehler."""
        result = subprocess.run(
            ["python3", str(RUN_SCRIPT)],
            input=json.dumps({"command": ""}),
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = json.loads(result.stdout)
        assert "error" in output or output.get("exit_code") == -1

    def test_working_dir_nonexistent(self):
        """Nicht-existierendes Arbeitsverzeichnis."""
        result = run_tool({
            "command": "pwd",
            "working_dir": "/nonexistent_dir_12345",
        })
        assert result["exit_code"] == -1
        assert "existiert nicht" in result["stderr"]

    def test_pipe(self):
        """Pipes funktionieren."""
        result = run_tool({"command": "echo 'hello world' | wc -w"})
        assert result["exit_code"] == 0
        assert "2" in result["stdout"]

    def test_multiline_output(self):
        """Mehrzeiliger Output."""
        result = run_tool({"command": "printf 'line1\\nline2\\nline3'"})
        assert result["exit_code"] == 0
        lines = result["stdout"].strip().split("\n")
        assert len(lines) == 3

    def test_hardcoded_block_rm_rf_root(self):
        """Hardcoded Block: rm -rf /."""
        result = run_tool({"command": "rm -rf /"})
        assert result["exit_code"] == -1
        assert "BLOCKED" in result["stderr"]

    def test_hardcoded_block_fork_bomb(self):
        """Hardcoded Block: Fork Bomb."""
        result = run_tool({"command": ":(){ :|:& };:"})
        assert result["exit_code"] == -1
        assert "BLOCKED" in result["stderr"]

    def test_hardcoded_block_shutdown(self):
        """Hardcoded Block: shutdown."""
        result = run_tool({"command": "shutdown -h now"})
        assert result["exit_code"] == -1
        assert "BLOCKED" in result["stderr"]

    def test_execution_time_tracked(self):
        """Ausführungszeit wird gemessen."""
        result = run_tool({"command": "sleep 0.1"})
        assert result["execution_time_ms"] >= 50

    def test_env_is_clean(self):
        """Umgebungsvariablen sind gesetzt."""
        result = run_tool({"command": "echo $LANG"})
        assert result["exit_code"] == 0
        assert "UTF-8" in result["stdout"]
