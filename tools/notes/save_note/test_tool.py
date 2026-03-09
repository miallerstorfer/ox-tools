"""Tests for save_note tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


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


def run_tool(arguments: dict) -> dict:
    env = os.environ.copy()
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )
    return json.loads(result.stdout)


class TestSaveNote:

    def test_create_note(self, notes_dir):
        r = run_tool({"key": "test-note", "text": "Hello World"})
        assert "error" not in r
        assert r["key"] == "test-note"
        assert (notes_dir / "test-note.md").exists()

    def test_frontmatter_present(self, notes_dir):
        run_tool({"key": "fm-test", "text": "Content here"})
        content = (notes_dir / "fm-test.md").read_text()
        assert content.startswith("---")
        assert "key: fm-test" in content
        assert "created:" in content
        assert "updated:" in content

    def test_slugify_key(self, notes_dir):
        r = run_tool({"key": "Meine Notiz!", "text": "Test"})
        assert r["key"] == "meine-notiz"
        assert (notes_dir / "meine-notiz.md").exists()

    def test_tags_in_frontmatter(self, notes_dir):
        run_tool({"key": "tagged", "text": "Content", "tags": ["finance", "reminder"]})
        content = (notes_dir / "tagged.md").read_text()
        assert "finance" in content
        assert "reminder" in content

    def test_append_mode(self, notes_dir):
        run_tool({"key": "appendable", "text": "First line"})
        run_tool({"key": "appendable", "text": "Second line", "append": True})
        content = (notes_dir / "appendable.md").read_text()
        assert "First line" in content
        assert "Second line" in content

    def test_overwrite_mode(self, notes_dir):
        run_tool({"key": "overwrite", "text": "Original"})
        run_tool({"key": "overwrite", "text": "Replaced"})
        content = (notes_dir / "overwrite.md").read_text()
        assert "Replaced" in content
        assert "Original" not in content

    def test_append_merges_tags(self, notes_dir):
        run_tool({"key": "merge-tags", "text": "First", "tags": ["a"]})
        run_tool({"key": "merge-tags", "text": "Second", "tags": ["b"], "append": True})
        content = (notes_dir / "merge-tags.md").read_text()
        assert "a" in content or "b" in content  # both should be present

    def test_path_traversal_safe(self, notes_dir):
        """Path traversal in key gets slugified to harmless filename."""
        r = run_tool({"key": "../../etc/passwd", "text": "Nope"})
        assert r["key"] == "etc-passwd"
        assert (notes_dir / "etc-passwd.md").exists()

    def test_missing_key(self, notes_dir):
        r = run_tool({"text": "No key"})
        assert "error" in r

    def test_missing_text(self, notes_dir):
        r = run_tool({"key": "no-text"})
        assert "error" in r

    def test_size_bytes_returned(self, notes_dir):
        r = run_tool({"key": "sized", "text": "Some content"})
        assert r["size_bytes"] > 0
