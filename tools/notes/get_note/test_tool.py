"""Tests for get_note tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"
SAVE_SCRIPT = TOOL_DIR.parent / "save_note" / "run.py"


@pytest.fixture
def notes_dir(tmp_path):
    d = tmp_path / "notes"
    d.mkdir()
    old = os.environ.get("NOTES_DIR_OVERRIDE", "")
    os.environ["NOTES_DIR_OVERRIDE"] = str(d)
    yield d
    if old:
        os.environ["NOTES_DIR_OVERRIDE"] = old
    else:
        os.environ.pop("NOTES_DIR_OVERRIDE", None)


def run_tool(script, arguments: dict) -> dict:
    env = os.environ.copy()
    result = subprocess.run(
        ["python3", str(script)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )
    return json.loads(result.stdout)


def save_note(key, text, tags=None):
    args = {"key": key, "text": text}
    if tags:
        args["tags"] = tags
    return run_tool(SAVE_SCRIPT, args)


class TestGetNote:

    def test_get_existing_note(self, notes_dir):
        save_note("my-note", "Hello World")
        r = run_tool(RUN_SCRIPT, {"key": "my-note"})
        assert "error" not in r
        assert r["key"] == "my-note"
        assert r["text"] == "Hello World"

    def test_frontmatter_parsed(self, notes_dir):
        save_note("tagged", "Content", tags=["finance", "etf"])
        r = run_tool(RUN_SCRIPT, {"key": "tagged"})
        assert r["tags"] == ["etf", "finance"] or set(r["tags"]) == {"finance", "etf"}
        assert r["created"] != ""
        assert r["updated"] != ""

    def test_not_found(self, notes_dir):
        r = run_tool(RUN_SCRIPT, {"key": "nonexistent"})
        assert "error" in r

    def test_missing_key(self, notes_dir):
        r = run_tool(RUN_SCRIPT, {})
        assert "error" in r

    def test_multiline_content(self, notes_dir):
        text = "Line 1\nLine 2\nLine 3"
        save_note("multiline", text)
        r = run_tool(RUN_SCRIPT, {"key": "multiline"})
        assert "Line 1" in r["text"]
        assert "Line 3" in r["text"]
