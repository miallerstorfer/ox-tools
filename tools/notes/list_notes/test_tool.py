"""Tests for list_notes tool."""

import json
import os
import subprocess
import time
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


class TestListNotes:

    def test_empty_directory(self, notes_dir):
        r = run_tool(RUN_SCRIPT, {})
        assert r["total"] == 0
        assert r["notes"] == []

    def test_list_all_notes(self, notes_dir):
        save_note("note-1", "First")
        save_note("note-2", "Second")
        save_note("note-3", "Third")
        r = run_tool(RUN_SCRIPT, {})
        assert r["total"] == 3

    def test_filter_by_tag(self, notes_dir):
        save_note("finance-note", "Finance stuff", tags=["finance"])
        save_note("other-note", "Other stuff", tags=["personal"])
        r = run_tool(RUN_SCRIPT, {"tag": "finance"})
        assert r["total"] == 1
        assert r["notes"][0]["key"] == "finance-note"

    def test_sort_by_key(self, notes_dir):
        save_note("banana", "B")
        save_note("apple", "A")
        save_note("cherry", "C")
        r = run_tool(RUN_SCRIPT, {"sort_by": "key"})
        keys = [n["key"] for n in r["notes"]]
        assert keys == ["apple", "banana", "cherry"]

    def test_limit(self, notes_dir):
        for i in range(5):
            save_note(f"note-{i}", f"Content {i}")
        r = run_tool(RUN_SCRIPT, {"limit": 3})
        assert r["total"] == 3

    def test_first_line_preview(self, notes_dir):
        save_note("preview", "This is the first line\nThis is the second line")
        r = run_tool(RUN_SCRIPT, {})
        assert r["notes"][0]["first_line"] == "This is the first line"

    def test_note_metadata(self, notes_dir):
        save_note("meta", "Content", tags=["tag1"])
        r = run_tool(RUN_SCRIPT, {})
        note = r["notes"][0]
        assert "key" in note
        assert "tags" in note
        assert "created" in note
        assert "updated" in note
        assert "size_bytes" in note
