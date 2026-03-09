#!/usr/bin/env python3
"""hash — Cryptographic hashing and secure random generation."""

import hashlib
import json
import os
import secrets
import string
import sys
from pathlib import Path

ALGORITHMS = {"sha256", "sha512", "md5"}
CHARSETS = {
    "full": string.ascii_letters + string.digits + "!@#$%^&*()_+-=[]{}|;:,.<>?",
    "alphanumeric": string.ascii_letters + string.digits,
    "hex": string.hexdigits[:16],  # 0-9a-f
}


def _hash_text(text: str, algorithm: str) -> dict:
    h = hashlib.new(algorithm)
    h.update(text.encode("utf-8"))
    return {
        "operation": "hash_text",
        "algorithm": algorithm,
        "hash": h.hexdigest(),
        "input_length": len(text),
    }


def _hash_file(path: str, algorithm: str) -> dict:
    # Validate path against filesystem allowlist
    sys.path.insert(0, str(Path(__file__).parent.parent.parent / "filesystem" / "_shared"))
    from path_validator import validate_read
    allowed, canonical, error = validate_read(path)
    if not allowed:
        return {"error": error}

    if not os.path.exists(canonical):
        return {"error": f"File not found: {path}"}

    h = hashlib.new(algorithm)
    with open(canonical, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            h.update(chunk)

    return {
        "operation": "hash_file",
        "algorithm": algorithm,
        "hash": h.hexdigest(),
        "path": canonical,
        "file_size": os.path.getsize(canonical),
    }


def _generate_password(length: int, charset: str) -> dict:
    length = max(1, min(length, 256))
    chars = CHARSETS.get(charset, CHARSETS["full"])
    password = "".join(secrets.choice(chars) for _ in range(length))
    return {
        "operation": "generate_password",
        "password": password,
        "length": len(password),
        "charset": charset,
    }


def _generate_token(length: int, charset: str) -> dict:
    length = max(1, min(length, 256))
    if charset == "hex":
        token = secrets.token_hex(length // 2)
        if len(token) < length:
            token = secrets.token_hex((length + 1) // 2)[:length]
    else:
        token = secrets.token_urlsafe(length)[:length]
    return {
        "operation": "generate_token",
        "token": token,
        "length": len(token),
    }


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    text_input = input_data.get("input", "")
    algorithm = input_data.get("algorithm", "sha256").strip().lower()
    length = input_data.get("length", 32)
    charset = input_data.get("charset", "full").strip().lower()

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation in ("hash_text", "hash_file") and algorithm not in ALGORITHMS:
        json.dump({"error": f"Unknown algorithm: {algorithm}. Use: {', '.join(sorted(ALGORITHMS))}"}, sys.stdout)
        sys.exit(1)

    if operation == "hash_text":
        if not text_input:
            json.dump({"error": "No input text provided"}, sys.stdout)
            sys.exit(1)
        result = _hash_text(text_input, algorithm)
    elif operation == "hash_file":
        if not text_input:
            json.dump({"error": "No file path provided"}, sys.stdout)
            sys.exit(1)
        result = _hash_file(text_input, algorithm)
    elif operation == "generate_password":
        result = _generate_password(length, charset)
    elif operation == "generate_token":
        result = _generate_token(length, charset)
    else:
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
