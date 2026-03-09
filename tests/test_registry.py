"""Tests for the tool registry."""

from server.registry import ToolRegistry


def test_scan_finds_all_tools(registry: ToolRegistry):
    """All built-in tools must be loaded."""
    expected = {
        "read_file", "write_file", "list_directory", "search_files",
        "git_status", "git_diff", "git_commit", "git_log",
        "git_clone", "git_branch", "git_checkout", "git_push", "git_pull",
        "system_info", "shell_exec", "weather_current", "weather_forecast",
        "web_fetch", "web_fetch_batch", "web_search",
        "rss_read", "rss_read_opml",
        "move_file", "file_info",
        "schedule_once", "schedule_recurring", "schedule_list", "schedule_cancel",
        "calculate", "percentage", "compound_interest", "weighted_average",
        "save_note", "get_note", "list_notes", "delete_note",
        "pdf_extract_text", "pdf_extract_tables", "pdf_metadata",
        "parse_json", "parse_csv", "filter_rows", "sort_rows", "aggregate",
        "http_get", "http_post",
        "ocr_extract", "describe_image",
        "net_check", "hash", "archive", "diff", "template_render", "regex", "env_config",
    }
    loaded = set(registry.tools.keys())
    for name in expected:
        assert name in loaded, f"Tool '{name}' not loaded"


def test_all_tools_have_valid_yaml(registry: ToolRegistry):
    for name, tool in registry.tools.items():
        assert tool.name, f"{name}: name missing"
        assert tool.category, f"{name}: category missing"
        assert tool.description, f"{name}: description missing"
        assert tool.permission_level, f"{name}: permission_level missing"
        assert tool.execution.entrypoint, f"{name}: execution.entrypoint missing"


def test_tool_dirs_exist(registry: ToolRegistry):
    for name in registry.tools:
        tool_dir = registry.get_tool_dir(name)
        assert tool_dir is not None
        assert tool_dir.exists()


def test_entrypoints_exist(registry: ToolRegistry):
    for name, tool in registry.tools.items():
        tool_dir = registry.get_tool_dir(name)
        entrypoint = tool_dir / tool.execution.entrypoint
        assert entrypoint.exists(), f"Entrypoint missing for '{name}': {entrypoint}"


def test_get_tools_by_category(registry: ToolRegistry):
    assert len(registry.get_tools_by_category("filesystem")) >= 6
    assert len(registry.get_tools_by_category("git")) >= 9


def test_count_by_maturity(registry: ToolRegistry):
    counts = registry.count_by_maturity()
    assert counts.get("stable", 0) >= 47


def test_multi_path_override():
    """Later paths override earlier ones on name collision."""
    import tempfile
    from pathlib import Path
    import yaml

    with tempfile.TemporaryDirectory() as path1, tempfile.TemporaryDirectory() as path2:
        # Create same tool in both paths
        for base, desc in [(path1, "first"), (path2, "second")]:
            tool_dir = Path(base) / "test" / "my_tool"
            tool_dir.mkdir(parents=True)
            (tool_dir / "run.sh").write_text("#!/bin/bash\necho '{}'")
            with open(tool_dir / "tool.yaml", "w") as f:
                yaml.dump({
                    "name": "my_tool",
                    "category": "test",
                    "description": desc,
                    "permission_level": "read",
                    "maturity": "stable",
                    "execution": {"type": "shell", "entrypoint": "run.sh"},
                }, f)

        reg = ToolRegistry()
        reg.scan([Path(path1), Path(path2)])

        # Second path should win
        tool = reg.get_tool("my_tool")
        assert tool is not None
        assert tool.description == "second"
