"""
Shared path validation for all filesystem tools.

Loads allowed_paths from config/filesystem.yaml.
Every filesystem operation MUST call validate_path() before accessing the filesystem.
Uses os.path.realpath() for canonicalization to prevent path traversal.
"""

import os
import yaml
from pathlib import Path
from typing import List, Tuple


# Config loading
def _find_config() -> dict:
    """Find and load filesystem.yaml — checks multiple locations."""
    candidates = [
        Path(os.environ.get("TOOL_SERVER_CONFIG", "")).parent / "filesystem.yaml",  # adam-tools
        Path(__file__).resolve().parent.parent.parent.parent / "config" / "filesystem.yaml",  # ox-tools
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
ALLOWED_PATHS: List[str] = _CONFIG.get("allowed_paths", [])
MAX_READ_BYTES: int = _CONFIG.get("max_read_bytes", 10_485_760)
MAX_WRITE_BYTES: int = _CONFIG.get("max_write_bytes", 5_242_880)
BLOCKED_EXTENSIONS: List[str] = _CONFIG.get("blocked_extensions", [])
SHOW_HIDDEN: bool = _CONFIG.get("show_hidden", False)

# Resolve allowed paths once at import time
_RESOLVED_ALLOWED: List[str] = []
for p in ALLOWED_PATHS:
    resolved = os.path.realpath(os.path.expanduser(p))
    _RESOLVED_ALLOWED.append(resolved)


def validate_path(path: str) -> Tuple[bool, str, str]:
    """
    Validate that a path is within the allowlist.

    Returns: (allowed, canonical_path, error_message)
    - allowed: True if path is safe to access
    - canonical_path: The resolved, canonical path
    - error_message: Empty if allowed, reason if not

    Canonicalization:
    - Expands ~ to home directory
    - Resolves symlinks
    - Resolves .., ., etc.
    - Result is an absolute path with no traversal components
    """
    if not path:
        return False, "", "Empty path"

    if not _RESOLVED_ALLOWED:
        return False, "", "No allowed paths configured (fail-safe)"

    # Canonicalize
    canonical = os.path.realpath(os.path.expanduser(path))

    # Check against allowlist
    for allowed in _RESOLVED_ALLOWED:
        if canonical.startswith(allowed + os.sep) or canonical == allowed:
            return True, canonical, ""

    return False, canonical, f"Path outside allowed directories: {canonical}"


def validate_read(path: str) -> Tuple[bool, str, str]:
    """Validate a path for reading. Checks allowlist + extension + size."""
    allowed, canonical, error = validate_path(path)
    if not allowed:
        return False, canonical, error

    # Check blocked extensions
    ext = os.path.splitext(canonical)[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        return False, canonical, f"Blocked file extension: {ext}"

    # Check file size
    try:
        size = os.path.getsize(canonical)
        if size > MAX_READ_BYTES:
            return False, canonical, f"File too large: {size} bytes (max {MAX_READ_BYTES})"
    except OSError:
        pass  # File might not exist yet, that's ok for the check

    return True, canonical, ""


def validate_write(path: str, content_size: int = 0) -> Tuple[bool, str, str]:
    """Validate a path for writing. Checks allowlist + size limit."""
    allowed, canonical, error = validate_path(path)
    if not allowed:
        return False, canonical, error

    if content_size > MAX_WRITE_BYTES:
        return False, canonical, f"Content too large: {content_size} bytes (max {MAX_WRITE_BYTES})"

    return True, canonical, ""


def validate_move(source: str, destination: str) -> Tuple[bool, str, str, str]:
    """Validate both source and destination for move. Both must be in allowlist."""
    src_ok, src_canonical, src_error = validate_path(source)
    if not src_ok:
        return False, src_canonical, "", f"Source: {src_error}"

    dst_ok, dst_canonical, dst_error = validate_path(destination)
    if not dst_ok:
        return False, src_canonical, dst_canonical, f"Destination: {dst_error}"

    return True, src_canonical, dst_canonical, ""
