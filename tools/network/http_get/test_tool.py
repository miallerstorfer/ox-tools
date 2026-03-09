"""Tests for http_get tool."""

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
    """Mock API server for testing."""

    def do_GET(self):
        if self.path == "/api/data":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"result": "ok", "value": 42}).encode())
        elif self.path == "/api/text":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Hello plain text")
        elif self.path == "/api/not-found":
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "not found"}).encode())
        elif self.path.startswith("/api/echo-headers"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            headers = {k: v for k, v in self.headers.items()}
            self.wfile.write(json.dumps({"headers": headers}).encode())
        elif self.path == "/api/slow":
            import time
            time.sleep(5)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")
        else:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"path": self.path}).encode())

    def log_message(self, format, *args):
        pass  # Suppress logs


@pytest.fixture(scope="module")
def mock_server():
    """Start a mock API server on a random port."""
    server = HTTPServer(("127.0.0.1", 0), _MockAPIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield port
    server.shutdown()


def _make_config(tmp_path, allowed_domains, api_keys=None):
    """Create a temp http_client.yaml and tool_server.yaml for testing."""
    config_dir = tmp_path / "_config"
    config_dir.mkdir(exist_ok=True)

    http_config = {
        "allowed_domains": allowed_domains,
        "default_timeout": 10,
        "max_timeout": 30,
        "max_response_bytes": 1048576,
        "max_request_bytes": 1048576,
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


class TestDomainValidation:

    def test_allowed_domain(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/data"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" not in r
        assert r["status_code"] == 200
        assert r["data"]["result"] == "ok"

    def test_blocked_domain(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"url": "https://evil.example.com/api"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "Domain not allowed" in r["error"]

    def test_empty_allowlist(self, tmp_path):
        config = _make_config(tmp_path, [])
        r = run_tool(
            {"url": "https://any.example.com/api"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "No allowed domains configured" in r["error"]

    def test_subdomain_match(self, tmp_path, mock_server):
        """v1.api.open-meteo.com should match 'api.open-meteo.com'."""
        # Can't actually connect to subdomain, but test the validation logic
        config = _make_config(tmp_path, ["api.open-meteo.com"])
        r = run_tool(
            {"url": "https://v1.api.open-meteo.com/test"},
            {"TOOL_SERVER_CONFIG": config},
        )
        # Domain should be allowed (connection may fail, but not domain error)
        if "error" in r:
            assert "Domain not allowed" not in r["error"]

    def test_partial_match_blocked(self, tmp_path):
        """evil-api.open-meteo.com should NOT match 'api.open-meteo.com'."""
        config = _make_config(tmp_path, ["api.open-meteo.com"])
        r = run_tool(
            {"url": "https://evil-api.open-meteo.com/test"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert "Domain not allowed" in r["error"]

    def test_empty_url(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({"url": ""}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r

    def test_invalid_scheme(self, tmp_path):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool({"url": "ftp://localhost/file"}, {"TOOL_SERVER_CONFIG": config})
        assert "error" in r

    def test_localhost_allowed(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["localhost"])
        r = run_tool(
            {"url": f"http://localhost:{mock_server}/api/data"},
            {"TOOL_SERVER_CONFIG": config},
        )
        # localhost resolves to 127.0.0.1, but hostname is "localhost"
        assert "error" not in r or "Domain not allowed" not in r.get("error", "")


class TestResponseParsing:

    def test_json_response(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/data"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"]["value"] == 42
        assert r["response_bytes"] > 0
        assert r["time_ms"] >= 0

    def test_parse_json_false(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/text", "parse_json": False},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"] == "Hello plain text"

    def test_http_404(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/not-found"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["status_code"] == 404
        assert "error" in r

    def test_connection_error(self, tmp_path):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": "http://127.0.0.1:59999/api/data"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
        assert r["status_code"] == 0


class TestHeaders:

    def test_custom_headers(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {
                "url": f"http://127.0.0.1:{mock_server}/api/echo-headers",
                "headers": {"X-Custom": "test-value"},
            },
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"]["headers"]["X-Custom"] == "test-value"

    def test_default_user_agent(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo-headers"},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert r["data"]["headers"]["User-Agent"] == "test/1.0"


class TestApiKeyInjection:

    def test_api_key_as_header(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"], api_keys={
            "127.0.0.1": {"env": "TEST_API_KEY", "header": "X-Api-Key"},
        })
        env = {"TOOL_SERVER_CONFIG": config, "TEST_API_KEY": "secret123"}
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo-headers"},
            env,
        )
        assert r["data"]["headers"]["X-Api-Key"] == "secret123"

    def test_api_key_as_param(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"], api_keys={
            "127.0.0.1": {"env": "TEST_API_KEY", "param": "apikey"},
        })
        env = {"TOOL_SERVER_CONFIG": config, "TEST_API_KEY": "secret456"}
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/data"},
            env,
        )
        # URL should be redacted in output
        assert "secret456" not in r["url"]

    def test_missing_env_var_no_injection(self, tmp_path, mock_server):
        config = _make_config(tmp_path, ["127.0.0.1"], api_keys={
            "127.0.0.1": {"env": "NONEXISTENT_KEY_VAR", "header": "X-Api-Key"},
        })
        env = {"TOOL_SERVER_CONFIG": config}
        # Remove env var if it exists
        env.pop("NONEXISTENT_KEY_VAR", None)
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/echo-headers"},
            env,
        )
        assert "X-Api-Key" not in r["data"]["headers"]


class TestTimeout:

    def test_short_timeout(self, tmp_path, mock_server):
        """Request to slow endpoint with short timeout should fail."""
        config = _make_config(tmp_path, ["127.0.0.1"])
        r = run_tool(
            {"url": f"http://127.0.0.1:{mock_server}/api/slow", "timeout": 1},
            {"TOOL_SERVER_CONFIG": config},
        )
        assert "error" in r
