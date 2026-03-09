"""Tests for hash tool."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


def _sandbox_env(sandbox_dir):
    config_dir = sandbox_dir / "_config"
    config_dir.mkdir(exist_ok=True)
    (config_dir / "filesystem.yaml").write_text(
        f'allowed_paths:\n  - "{sandbox_dir}"\nmax_read_bytes: 10485760\n'
    )
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(config_dir / "tool_server.yaml")}


def run_tool(arguments: dict, sandbox_dir=None) -> dict:
    env = os.environ.copy()
    if sandbox_dir:
        env.update(_sandbox_env(sandbox_dir))
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=10,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


class TestHashText:

    def test_sha256_known(self):
        r = run_tool({"operation": "hash_text", "input": "hello"})
        assert r["hash"] == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
        assert r["algorithm"] == "sha256"

    def test_sha512(self):
        r = run_tool({"operation": "hash_text", "input": "hello", "algorithm": "sha512"})
        assert r["algorithm"] == "sha512"
        assert len(r["hash"]) == 128  # SHA-512 hex is 128 chars

    def test_md5(self):
        r = run_tool({"operation": "hash_text", "input": "hello", "algorithm": "md5"})
        assert r["hash"] == "5d41402abc4b2a76b9719d911017c592"

    def test_empty_input(self):
        r = run_tool({"operation": "hash_text", "input": ""})
        assert "error" in r

    def test_unknown_algorithm(self):
        r = run_tool({"operation": "hash_text", "input": "test", "algorithm": "sha3"})
        assert "error" in r


class TestHashFile:

    def test_hash_file(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello")
        r = run_tool({"operation": "hash_file", "input": str(f)}, sandbox_dir=tmp_path)
        assert r["hash"] == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"

    def test_hash_file_outside_allowlist(self, tmp_path):
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, mode="w") as f:
            f.write("test")
            path = f.name
        try:
            r = run_tool({"operation": "hash_file", "input": path}, sandbox_dir=tmp_path)
            assert "error" in r
        finally:
            os.unlink(path)

    def test_hash_file_not_found(self, tmp_path):
        r = run_tool({"operation": "hash_file", "input": str(tmp_path / "nope.txt")}, sandbox_dir=tmp_path)
        assert "error" in r


class TestGeneratePassword:

    def test_password_length(self):
        r = run_tool({"operation": "generate_password", "length": 16})
        assert len(r["password"]) == 16

    def test_password_full_charset(self):
        # Generate a long password — statistically it should contain special chars
        r = run_tool({"operation": "generate_password", "length": 100, "charset": "full"})
        assert len(r["password"]) == 100

    def test_password_alphanumeric(self):
        r = run_tool({"operation": "generate_password", "length": 50, "charset": "alphanumeric"})
        assert r["password"].isalnum()

    def test_password_hex(self):
        r = run_tool({"operation": "generate_password", "length": 32, "charset": "hex"})
        assert all(c in "0123456789abcdef" for c in r["password"])


class TestGenerateToken:

    def test_token_length(self):
        r = run_tool({"operation": "generate_token", "length": 32, "charset": "hex"})
        assert len(r["token"]) == 32

    def test_token_randomness(self):
        r1 = run_tool({"operation": "generate_token", "length": 32})
        r2 = run_tool({"operation": "generate_token", "length": 32})
        assert r1["token"] != r2["token"]


class TestErrors:

    def test_missing_operation(self):
        r = run_tool({})
        assert "error" in r

    def test_unknown_operation(self):
        r = run_tool({"operation": "encrypt"})
        assert "error" in r
