"""Tests for describe_image tool."""

import json
import os
import struct
import subprocess
import threading
import zlib
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

import pytest
import yaml

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


class _MockVisionHandler(BaseHTTPRequestHandler):
    """Mock vision model API that echoes the prompt type."""

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(content_length).decode())

        # Extract the text prompt
        prompt = ""
        for msg in body.get("messages", []):
            content = msg.get("content", [])
            if isinstance(content, list):
                for part in content:
                    if part.get("type") == "text":
                        prompt = part.get("text", "")

        # Echo back a description that includes prompt keywords for verification
        if "chart" in prompt.lower():
            desc = "This chart shows an upward trend in the data."
        elif "document" in prompt.lower():
            desc = "This document contains a header and three sections."
        elif "photograph" in prompt.lower():
            desc = "A scenic landscape with mountains and a lake."
        else:
            desc = "A general description of the image contents."

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "choices": [{"message": {"content": desc}}],
        }).encode())

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def mock_vision_server():
    server = HTTPServer(("127.0.0.1", 0), _MockVisionHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield port
    server.shutdown()


def _create_test_image(path):
    """Create a minimal valid PNG file."""
    width, height = 1, 1

    def chunk(chunk_type, data):
        c = chunk_type + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"\x00\xff\x00\x00"
    idat = zlib.compress(raw)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", idat)
    png += chunk(b"IEND", b"")

    with open(path, "wb") as f:
        f.write(png)


def _sandbox_env(sandbox_dir, vision_port=None):
    config_dir = sandbox_dir / "_config"
    config_dir.mkdir(exist_ok=True)

    (config_dir / "filesystem.yaml").write_text(
        f'allowed_paths:\n  - "{sandbox_dir}"\nmax_read_bytes: 10485760\n'
    )

    vision_config = {
        "model": {
            "url": f"http://127.0.0.1:{vision_port}/v1/chat/completions" if vision_port else "http://127.0.0.1:99999/v1/chat/completions",
            "name": "test-vision-model",
            "timeout_seconds": 10,
        },
        "image": {
            "max_file_bytes": 1048576,
            "allowed_formats": [".jpg", ".jpeg", ".png", ".gif", ".webp"],
        },
        "describe": {
            "max_tokens": 512,
        },
    }
    (config_dir / "vision.yaml").write_text(yaml.dump(vision_config))
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    return {"TOOL_SERVER_CONFIG": str(config_dir / "tool_server.yaml")}


def run_tool(arguments: dict, sandbox_dir=None, vision_port=None) -> dict:
    env = os.environ.copy()
    if sandbox_dir:
        env.update(_sandbox_env(sandbox_dir, vision_port))
    result = subprocess.run(
        ["python3", str(RUN_SCRIPT)],
        input=json.dumps(arguments),
        capture_output=True, text=True, timeout=15,
        env=env,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": f"No JSON output. stderr: {result.stderr}"}


class TestPathValidation:

    def test_missing_path(self, tmp_path):
        r = run_tool({"path": ""}, sandbox_dir=tmp_path)
        assert "error" in r

    def test_nonexistent_file(self, tmp_path):
        r = run_tool({"path": str(tmp_path / "nope.png")}, sandbox_dir=tmp_path)
        assert "error" in r

    def test_disallowed_format(self, tmp_path):
        exe = tmp_path / "bad.exe"
        exe.write_bytes(b"\x00" * 100)
        r = run_tool({"path": str(exe)}, sandbox_dir=tmp_path)
        assert "error" in r


class TestDescribeWithMock:

    def test_general_focus(self, tmp_path, mock_vision_server):
        img = tmp_path / "test.png"
        _create_test_image(img)
        r = run_tool({"path": str(img)}, sandbox_dir=tmp_path, vision_port=mock_vision_server)
        assert "error" not in r, r.get("error")
        assert "general description" in r["description"].lower()
        assert r["focus"] == "general"
        assert r["model"] == "test-vision-model"

    def test_chart_focus(self, tmp_path, mock_vision_server):
        img = tmp_path / "chart.png"
        _create_test_image(img)
        r = run_tool(
            {"path": str(img), "focus": "chart"},
            sandbox_dir=tmp_path, vision_port=mock_vision_server,
        )
        assert "error" not in r
        assert "chart" in r["description"].lower()
        assert r["focus"] == "chart"

    def test_document_focus(self, tmp_path, mock_vision_server):
        img = tmp_path / "doc.png"
        _create_test_image(img)
        r = run_tool(
            {"path": str(img), "focus": "document"},
            sandbox_dir=tmp_path, vision_port=mock_vision_server,
        )
        assert "error" not in r
        assert "document" in r["description"].lower()

    def test_photo_focus(self, tmp_path, mock_vision_server):
        img = tmp_path / "photo.png"
        _create_test_image(img)
        r = run_tool(
            {"path": str(img), "focus": "photo"},
            sandbox_dir=tmp_path, vision_port=mock_vision_server,
        )
        assert "error" not in r
        assert r["focus"] == "photo"

    def test_custom_language(self, tmp_path, mock_vision_server):
        img = tmp_path / "lang.png"
        _create_test_image(img)
        r = run_tool(
            {"path": str(img), "language": "English"},
            sandbox_dir=tmp_path, vision_port=mock_vision_server,
        )
        assert "error" not in r

    def test_invalid_focus(self, tmp_path, mock_vision_server):
        img = tmp_path / "bad.png"
        _create_test_image(img)
        r = run_tool(
            {"path": str(img), "focus": "unknown"},
            sandbox_dir=tmp_path, vision_port=mock_vision_server,
        )
        assert "error" in r

    def test_model_name_in_output(self, tmp_path, mock_vision_server):
        img = tmp_path / "model.png"
        _create_test_image(img)
        r = run_tool({"path": str(img)}, sandbox_dir=tmp_path, vision_port=mock_vision_server)
        assert r["model"] == "test-vision-model"

    def test_vision_model_unreachable(self, tmp_path):
        img = tmp_path / "nomodel.png"
        _create_test_image(img)
        r = run_tool({"path": str(img)}, sandbox_dir=tmp_path, vision_port=None)
        assert "error" in r
