"""Tests for http_post tool."""

import json
import os
import subprocess
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).parent
RUN_SCRIPT = TOOL_DIR / "run.py"


class _MockAPIHandler(BaseHTTPRequestHandler):
    """Mock API server for POST testing."""

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length else ""

        if self.path == "/api/echo":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            try:
                parsed_body = json.loads(body) if body else {}
            except json.JSONDecodeError:
                parsed_body = body
            self.wfile.write(json.dumps({
                "received": parsed_body,
                "content_type": self.headers.get("Content-Type", ""),
                "method": "POST",
            }).encode())
        elif self.path == "/api/created":
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"id": 123, "status": "created"}).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def mock_server():
    server = HTTPServer(("127.0.0.1", 0), _MockAPIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield port
    server.shutdown()


def _make_config(tmp_path, allowed_domains, api_keys=None):
    config_dir = tmp_path / "_config"
    config_dir.mkdir(exist_ok=True)

    http_config = {
        "allowed_domains": allowed_domains,
        "default_timeout": 10,
        "max_timeout": 30,
        "max_response_bytes": 1048576,
        "max_request_bytes": 1024,  # Small limit for body size test
        "default_headers": {"User-Agent": "test/1.0", "Accept": "application/json"},
    }
    if api_keys:
        http_config["api_keys"] = api_keys

    import yaml
    (config_dir / "http_client.yaml").write_text(yaml.dump(http_config))
    (config_dir / "tool_server.yaml").write_text("server:\n  port: 8800\n")
    return str(config_dir / "tool_server.yaml")


def run_tool(arguments: dict, env_override: dict = None) -> dict:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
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


class TestPostBasic:

    def test_post_success(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo", "body": {"msg": "hello"}},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert r["status_code"] == 200
        assert r["data"]["received"]["msg"] == "hello"

    def test_post_blocked_domain(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"url": "https://evil.example.com/api", "body": {"data": "x"}},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "Domain not allowed" in r["error"]

    def test_post_201_created(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/created", "body": {}},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["status_code"] == 201
        assert r["data"]["status"] == "created"


class TestPostBody:

    def test_json_content_type(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo", "body": {"key": "val"}},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"]["content_type"] == "application/json"

    def test_body_too_large(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        # Config has max_request_bytes=1024, send more
        large_body = {"data": "x" * 2000}
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo", "body": large_body},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "too large" in r["error"]

    def test_empty_body(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo", "body": {}},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert r["data"]["received"] == {}


class TestPostErrors:

    def test_empty_url(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({"url": ""}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r

    def test_missing_url(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r

    def test_invalid_scheme(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({"url": "ftp://localhost/x"}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r
