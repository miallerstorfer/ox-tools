"""
Shared validation for git tools.

Validates:
- repo_path is within allowed_paths
- remote URLs are on allowed_remotes
- protected branches are not directly modified
"""

import os
import re
import yaml
from pathlib import Path
from typing import List, Tuple
from urllib.parse import urlparse


def _find_config() -> dict:
    """Find and load git.yaml — checks multiple locations."""
    candidates = [
        Path(os.environ.get("TOOL_SERVER_CONFIG", "")).parent / "git.yaml",
        Path(__file__).resolve().parent.parent.parent.parent / "config" / "git.yaml",
    ]
    for path in candidates:
        try:
            if path.exists():
                with open(path) as f:
                    return yaml.safe_load(f) or {}
        except (OSError, TypeError):
            continue
    return {}


_CONFIG = _find_config()
ALLOWED_PATHS: List[str] = _CONFIG.get("allowed_paths", ["~/repos", "~/workspace"])
CLONE_BASE_PATHS: List[str] = _CONFIG.get("clone_base_paths", ["~/repos"])
ALLOWED_REMOTES: List[str] = _CONFIG.get("allowed_remotes", ["git.office", "github.com", "localhost", "127.0.0.1"])
PROTECTED_BRANCHES: List[str] = _CONFIG.get("protected_branches", ["main", "master", "production"])
MAX_DIFF_LINES: int = _CONFIG.get("max_diff_lines", 1000)
MAX_LOG_ENTRIES: int = _CONFIG.get("max_log_entries", 50)

_RESOLVED_ALLOWED = [os.path.realpath(os.path.expanduser(p)) for p in ALLOWED_PATHS]
_RESOLVED_CLONE_BASES = [os.path.realpath(os.path.expanduser(p)) for p in CLONE_BASE_PATHS]


def validate_repo_path(path: str) -> Tuple[bool, str, str]:
    """Validate that a repo path is within allowed directories."""
    if not path:
        return False, "", "Empty path"
    if not _RESOLVED_ALLOWED:
        return False, "", "No allowed paths configured (fail-safe)"
    canonical = os.path.realpath(os.path.expanduser(path))
    for allowed in _RESOLVED_ALLOWED:
        if canonical.startswith(allowed + os.sep) or canonical == allowed:
            return True, canonical, ""
    return False, canonical, f"Repo path outside allowed directories: {canonical}"


def validate_clone_target(path: str) -> Tuple[bool, str, str]:
    """Validate that a clone target is within allowed clone base paths."""
    if not path:
        return False, "", "Empty clone target"
    if not _RESOLVED_CLONE_BASES:
        return False, "", "No clone base paths configured (fail-safe)"
    canonical = os.path.realpath(os.path.expanduser(path))
    for base in _RESOLVED_CLONE_BASES:
        if canonical.startswith(base + os.sep) or canonical == base:
            return True, canonical, ""
    return False, canonical, f"Clone target outside allowed directories: {canonical}"


def validate_remote_url(url: str) -> Tuple[bool, str]:
    """Validate that a remote URL is on an allowed host."""
    if not url:
        return False, "Empty remote URL"

    # Local filesystem paths are allowed (repo_path sandbox handles security)
    if url.startswith("/") or url.startswith("./") or url.startswith("../"):
        return True, ""

    # SSH format: git@host:path or ssh://git@host/path
    ssh_match = re.match(r'^(?:ssh://)?(?:\w+@)?([\w.\-]+)[:/]', url)
    if ssh_match:
        host = ssh_match.group(1)
        if any(allowed in host for allowed in ALLOWED_REMOTES):
            return True, ""
        return False, f"Remote host not allowed: {host}"

    # HTTPS format
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if any(allowed in host for allowed in ALLOWED_REMOTES):
            return True, ""
        return False, f"Remote host not allowed: {host}"
    except Exception:
        return False, f"Cannot parse remote URL: {url}"


def is_protected_branch(branch: str) -> bool:
    """Check if a branch is protected."""
    return branch in PROTECTED_BRANCHES
