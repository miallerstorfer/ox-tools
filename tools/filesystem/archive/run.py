#!/usr/bin/env python3
"""archive — Create, extract, and list archives (tar.gz, zip)."""

import json
import os
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "_shared"))
from path_validator import validate_path, validate_read


def _validate_extract_path(member_path: str, dest_dir: str) -> bool:
    """Zip-Slip protection: ensure extracted path stays within destination."""
    abs_path = os.path.realpath(os.path.join(dest_dir, member_path))
    return abs_path.startswith(os.path.realpath(dest_dir) + os.sep) or \
           abs_path == os.path.realpath(dest_dir)


def _create_tar(source: str, destination: str) -> dict:
    try:
        with tarfile.open(destination, "w:gz") as tar:
            tar.add(source, arcname=os.path.basename(source))
        size = os.path.getsize(destination)
        return {"operation": "create", "path": destination, "format": "tar.gz", "size_bytes": size}
    except Exception as e:
        return {"error": f"Failed to create tar.gz: {e}"}


def _create_zip(source: str, destination: str) -> dict:
    try:
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as zf:
            if os.path.isdir(source):
                for root, dirs, files in os.walk(source):
                    for f in files:
                        filepath = os.path.join(root, f)
                        arcname = os.path.relpath(filepath, os.path.dirname(source))
                        zf.write(filepath, arcname)
            else:
                zf.write(source, os.path.basename(source))
        size = os.path.getsize(destination)
        return {"operation": "create", "path": destination, "format": "zip", "size_bytes": size}
    except Exception as e:
        return {"error": f"Failed to create zip: {e}"}


def _extract_tar(source: str, destination: str) -> dict:
    try:
        with tarfile.open(source, "r:*") as tar:
            # Check all members for path traversal
            for member in tar.getmembers():
                if not _validate_extract_path(member.name, destination):
                    return {"error": f"Path traversal detected in archive: {member.name}"}
            tar.extractall(destination)
            files = [m.name for m in tar.getmembers()]
        return {"operation": "extract", "path": destination, "files": files, "count": len(files)}
    except Exception as e:
        return {"error": f"Failed to extract tar: {e}"}


def _extract_zip(source: str, destination: str) -> dict:
    try:
        with zipfile.ZipFile(source, "r") as zf:
            # Check all members for path traversal
            for info in zf.infolist():
                if not _validate_extract_path(info.filename, destination):
                    return {"error": f"Path traversal detected in archive: {info.filename}"}
            zf.extractall(destination)
            files = zf.namelist()
        return {"operation": "extract", "path": destination, "files": files, "count": len(files)}
    except Exception as e:
        return {"error": f"Failed to extract zip: {e}"}


def _list_tar(source: str) -> dict:
    try:
        with tarfile.open(source, "r:*") as tar:
            files = []
            for m in tar.getmembers():
                files.append({"name": m.name, "size": m.size, "type": "dir" if m.isdir() else "file"})
        return {"operation": "list_contents", "path": source, "files": files, "count": len(files)}
    except Exception as e:
        return {"error": f"Failed to list tar: {e}"}


def _list_zip(source: str) -> dict:
    try:
        with zipfile.ZipFile(source, "r") as zf:
            files = []
            for info in zf.infolist():
                files.append({
                    "name": info.filename,
                    "size": info.file_size,
                    "type": "dir" if info.filename.endswith("/") else "file",
                })
        return {"operation": "list_contents", "path": source, "files": files, "count": len(files)}
    except Exception as e:
        return {"error": f"Failed to list zip: {e}"}


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    source = input_data.get("source", "").strip()
    destination = input_data.get("destination", "").strip()
    fmt = input_data.get("format", "tar.gz").strip()

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation not in ("create", "extract", "list_contents"):
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    if not source:
        json.dump({"error": "No source path provided"}, sys.stdout)
        sys.exit(1)

    # Validate source path
    ok, src_canonical, err = validate_path(source)
    if not ok:
        json.dump({"error": err}, sys.stdout)
        sys.exit(1)

    if operation == "create":
        if not destination:
            json.dump({"error": "No destination path provided"}, sys.stdout)
            sys.exit(1)
        ok, dst_canonical, err = validate_path(destination)
        if not ok:
            json.dump({"error": err}, sys.stdout)
            sys.exit(1)
        if not os.path.exists(src_canonical):
            json.dump({"error": f"Source not found: {source}"}, sys.stdout)
            sys.exit(1)
        if fmt == "zip":
            result = _create_zip(src_canonical, dst_canonical)
        else:
            result = _create_tar(src_canonical, dst_canonical)

    elif operation == "extract":
        if not destination:
            json.dump({"error": "No destination path provided"}, sys.stdout)
            sys.exit(1)
        ok, dst_canonical, err = validate_path(destination)
        if not ok:
            json.dump({"error": err}, sys.stdout)
            sys.exit(1)
        if not os.path.exists(src_canonical):
            json.dump({"error": f"Archive not found: {source}"}, sys.stdout)
            sys.exit(1)
        os.makedirs(dst_canonical, exist_ok=True)
        if zipfile.is_zipfile(src_canonical):
            result = _extract_zip(src_canonical, dst_canonical)
        else:
            result = _extract_tar(src_canonical, dst_canonical)

    elif operation == "list_contents":
        if not os.path.exists(src_canonical):
            json.dump({"error": f"Archive not found: {source}"}, sys.stdout)
            sys.exit(1)
        if zipfile.is_zipfile(src_canonical):
            result = _list_zip(src_canonical)
        else:
            result = _list_tar(src_canonical)

    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
