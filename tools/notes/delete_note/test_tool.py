"""Tests for delete_note tool."""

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


def save_note(key, text):
    return run_tool(SAVE_SCRIPT, {"key": key, "text": text})


class TestDeleteNote:

    def test_delete_existing(self, notes_dir):
        save_note("to-delete", "Content")
        assert (notes_dir / "to-delete.md").exists()

        r = run_tool(RUN_SCRIPT, {"key": "to-delete"})
        assert r["deleted"] is True
        assert r["key"] == "to-delete"
        assert not (notes_dir / "to-delete.md").exists()

    def test_delete_not_found(self, notes_dir):
        r = run_tool(RUN_SCRIPT, {"key": "nonexistent"})
        assert "error" in r

    def test_missing_key(self, notes_dir):
        r = run_tool(RUN_SCRIPT, {})
        assert "error" in r

    def test_delete_then_get_fails(self, notes_dir):
        save_note("ephemeral", "Temporary")
        run_tool(RUN_SCRIPT, {"key": "ephemeral"})

        # get_note should fail
        get_script = TOOL_DIR.parent / "get_note" / "run.py"
        r = run_tool(get_script, {"key": "ephemeral"})
        assert "error" in r

    def test_delete_then_list_empty(self, notes_dir):
        save_note("only-one", "Content")
        run_tool(RUN_SCRIPT, {"key": "only-one"})

        list_script = TOOL_DIR.parent / "list_notes" / "run.py"
        r = run_tool(list_script, {})
        assert r["total"] == 0
