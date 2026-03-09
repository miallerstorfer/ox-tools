#!/usr/bin/env python3
"""net_check — Network health check: ping, port check, DNS resolve."""

import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import yaml


def _find_config() -> dict:
    candidates = []
    tsc = os.environ.get("TOOL_SERVER_CONFIG", "")
    if tsc:
        candidates.append(Path(tsc).parent / "net_check.yaml")
    candidates.append(
        Path(__file__).parent.parent.parent.parent / "config" / "net_check.yaml"
    )
    for path in candidates:
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f) or {}
    return {}


_CONFIG = _find_config()
ALLOWED_HOSTS = _CONFIG.get("allowed_hosts", [])


def _validate_host(host: str) -> str:
    """Validate host against allowlist. Returns error or empty string."""
    if not host:
        return "Empty host"
    if not ALLOWED_HOSTS:
        return "No allowed hosts configured (fail-safe)"
    if host not in ALLOWED_HOSTS:
        return f"Host not allowed: {host}"
    return ""


def _ping(host: str, timeout: int) -> dict:
    try:
        result = subprocess.run(
            ["ping", "-c", "1", "-W", str(timeout), host],
            capture_output=True, text=True, timeout=timeout + 2,
        )
        reachable = result.returncode == 0
        latency_ms = None
        if reachable:
            match = re.search(r"time[=<](\d+\.?\d*)\s*ms", result.stdout)
            if match:
                latency_ms = float(match.group(1))
        return {"reachable": reachable, "latency_ms": latency_ms}
    except subprocess.TimeoutExpired:
        return {"reachable": False, "latency_ms": None, "error": "Ping timeout"}
    except Exception as e:
        return {"reachable": False, "latency_ms": None, "error": str(e)}


def _port_check(host: str, port: int, timeout: int) -> dict:
    if port <= 0 or port > 65535:
        return {"open": False, "error": f"Invalid port: {port}"}
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        sock.close()
        return {"open": True, "port": port}
    except (ConnectionRefusedError, socket.timeout, OSError) as e:
        return {"open": False, "port": port, "error": str(e)}


def _dns_resolve(host: str) -> dict:
    try:
        results = socket.getaddrinfo(host, None)
        addresses = list(set(r[4][0] for r in results))
        return {"resolved": True, "addresses": sorted(addresses)}
    except socket.gaierror as e:
        return {"resolved": False, "addresses": [], "error": str(e)}


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        json.dump({"error": f"Invalid JSON: {e}"}, sys.stdout)
        sys.exit(1)

    operation = input_data.get("operation", "").strip()
    host = input_data.get("host", "").strip()
    port = input_data.get("port", 0)
    timeout = min(input_data.get("timeout", 5), 30)

    if not operation:
        json.dump({"error": "No operation specified"}, sys.stdout)
        sys.exit(1)

    if operation not in ("ping", "port_check", "dns_resolve"):
        json.dump({"error": f"Unknown operation: {operation}"}, sys.stdout)
        sys.exit(1)

    error = _validate_host(host)
    if error:
        json.dump({"error": error}, sys.stdout)
        sys.exit(1)

    if operation == "ping":
        result = _ping(host, timeout)
    elif operation == "port_check":
        if not port:
            json.dump({"error": "Port required for port_check"}, sys.stdout)
            sys.exit(1)
        result = _port_check(host, port, timeout)
    elif operation == "dns_resolve":
        result = _dns_resolve(host)

    json.dump({
        "operation": operation,
        "host": host,
        "result": result,
    }, sys.stdout)


if __name__ == "__main__":
    main()
