"""Tests for regex tool."""

import json
import subprocess
from pathlib import Path

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def run_tool(arguments: dict) -> dict:
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
    )
    return json.loads(result.stdout)


class TestMatch:

    def test_simple_match(self):
        r = run_tool({"operation": "match", "text": "abc 123 def 456", "pattern": r"\d+"})
        assert r["matches"] == ["123", "456"]
        assert r["count"] == 2

    def test_no_match(self):
        r = run_tool({"operation": "match", "text": "hello world", "pattern": r"\d+"})
        assert r["matches"] == []
        assert r["count"] == 0

    def test_case_insensitive(self):
        r = run_tool({"operation": "match", "text": "Hello WORLD hello", "pattern": "hello", "flags": "i"})
        assert r["count"] == 2

    def test_multiline(self):
        r = run_tool({
            "operation": "match",
            "text": "line1\nline2\nline3",
            "pattern": "^line\\d$",
            "flags": "m",
        })
        assert r["count"] == 3


class TestReplace:

    def test_simple_replace(self):
        r = run_tool({
            "operation": "replace",
            "text": "Hello World",
            "pattern": "World",
            "replacement": "Python",
        })
        assert r["result"] == "Hello Python"
        assert r["replacements"] == 1

    def test_replace_multiple(self):
        r = run_tool({
            "operation": "replace",
            "text": "aaa bbb aaa",
            "pattern": "aaa",
            "replacement": "xxx",
        })
        assert r["result"] == "xxx bbb xxx"
        assert r["replacements"] == 2

    def test_replace_with_groups(self):
        r = run_tool({
            "operation": "replace",
            "text": "2024-01-15",
            "pattern": r"(\d{4})-(\d{2})-(\d{2})",
            "replacement": r"\3.\2.\1",
        })
        assert r["result"] == "15.01.2024"


class TestExtract:

    def test_named_groups(self):
        r = run_tool({
            "operation": "extract",
            "text": "VGWL.DE (IE00B3RBWM25) and VFEM.DE (IE00B3VVMM84)",
            "pattern": r"(?P<ticker>\w+\.DE)\s*\((?P<isin>[A-Z]{2}\w{10})\)",
        })
        assert r["count"] == 2
        assert r["matches"][0]["ticker"] == "VGWL.DE"
        assert r["matches"][0]["isin"] == "IE00B3RBWM25"
        assert r["matches"][1]["ticker"] == "VFEM.DE"

    def test_email_extraction(self):
        r = run_tool({
            "operation": "extract",
            "text": "Contact user@example.com or admin@test.org",
            "pattern": r"(?P<email>[\w.+-]+@[\w-]+\.[\w.]+)",
        })
        assert r["count"] == 2
        assert r["matches"][0]["email"] == "user@example.com"

    def test_date_extraction(self):
        r = run_tool({
            "operation": "extract",
            "text": "Dates: 15.01.2024 and 28.02.2025",
            "pattern": r"(?P<day>\d{2})\.(?P<month>\d{2})\.(?P<year>\d{4})",
        })
        assert r["count"] == 2
        assert r["matches"][0]["year"] == "2024"

    def test_no_named_groups(self):
        r = run_tool({
            "operation": "extract",
            "text": "abc 123 def",
            "pattern": r"\d+",
        })
        assert r["matches"][0]["match"] == "123"


class TestErrors:

    def test_invalid_regex(self):
        r = run_tool({"operation": "match", "text": "test", "pattern": "[invalid"})
        assert "error" in r

    def test_empty_pattern(self):
        r = run_tool({"operation": "match", "text": "test", "pattern": ""})
        assert "error" in r

    def test_unknown_operation(self):
        r = run_tool({"operation": "split", "text": "test", "pattern": " "})
        assert "error" in r

    def test_pattern_too_long(self):
        r = run_tool({"operation": "match", "text": "test", "pattern": "a" * 600})
        assert "error" in r

    def test_empty_text_returns_empty(self):
        r = run_tool({"operation": "match", "text": "", "pattern": r"\d+"})
        assert r["count"] == 0
