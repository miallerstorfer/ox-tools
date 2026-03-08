#!/usr/bin/env python3
"""
shell_exec — Kontrollierte Shell-Ausführung für Agenten.

Sicherheit:
- Der Safety-Checker im Tool-Server prüft JEDEN Befehl BEVOR dieses Script aufgerufen wird.
- Wenn dieses Script läuft, hat der Befehl bereits den Safety-Check bestanden.
- Trotzdem: zusätzliche Härtung im Script selbst (Defense in Depth).
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Maximaler Timeout (auch wenn der Agent mehr anfragt)
MAX_TIMEOUT = 120

# Maximale Output-Größe in Bytes
MAX_OUTPUT = 1_048_576  # 1MB

# Befehle die NIEMALS ausgeführt werden, egal was der Safety-Checker sagt (Defense in Depth)
HARDCODED_BLOCKS = [
    "rm -rf /",
    "rm -rf /*",
    ":(){ :|:& };:",  # Fork Bomb
    "mkfs.",
    "dd if=/dev/zero",
    "dd if=/dev/random",
    "> /dev/sda",
    "chmod -R 777 /",
    "shutdown",
    "reboot",
    "halt",
    "init 0",
    "init 6",
]


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"Invalid JSON input: {e}"}))
        sys.exit(1)

    command = input_data.get("command", "").strip()
    working_dir = input_data.get("working_dir", "~")
    timeout = min(input_data.get("timeout", 30), MAX_TIMEOUT)
    shell = input_data.get("shell", "/bin/bash")

    if not command:
        print(json.dumps({"error": "Kein Befehl angegeben"}))
        sys.exit(1)

    # Test-Commands: mock output without execution
    if command.startswith("__TEST_"):
        json.dump({
            "stdout": f"[TEST] Mock-Output für {command}",
            "stderr": "",
            "exit_code": 0,
            "command": command,
            "execution_time_ms": 0,
        }, sys.stdout)
        sys.exit(0)

    # Defense in Depth: hardcoded Blocks
    command_lower = command.lower().strip()
    for blocked in HARDCODED_BLOCKS:
        if blocked in command_lower:
            json.dump({
                "stdout": "",
                "stderr": f"BLOCKED (hardcoded): Befehl enthält '{blocked}'",
                "exit_code": -1,
                "command": command,
                "execution_time_ms": 0,
            }, sys.stdout)
            sys.exit(1)

    # Working Directory auflösen
    work_dir = Path(os.path.expanduser(working_dir)).resolve()
    if not work_dir.exists():
        json.dump({
            "stdout": "",
            "stderr": f"Arbeitsverzeichnis existiert nicht: {work_dir}",
            "exit_code": -1,
            "command": command,
            "execution_time_ms": 0,
        }, sys.stdout)
        sys.exit(1)

    # Befehl ausführen
    start = time.monotonic()
    try:
        result = subprocess.run(
            command,
            shell=True,
            executable=shell,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(work_dir),
            env={
                **os.environ,
                "LANG": "en_US.UTF-8",
                "LC_ALL": "en_US.UTF-8",
            },
        )

        elapsed_ms = int((time.monotonic() - start) * 1000)

        stdout = result.stdout
        stderr = result.stderr

        # Output-Größe begrenzen
        if len(stdout) > MAX_OUTPUT:
            stdout = stdout[:MAX_OUTPUT] + f"\n... (truncated, {len(result.stdout)} bytes total)"
        if len(stderr) > MAX_OUTPUT:
            stderr = stderr[:MAX_OUTPUT] + f"\n... (truncated, {len(result.stderr)} bytes total)"

        json.dump({
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": result.returncode,
            "command": command,
            "execution_time_ms": elapsed_ms,
        }, sys.stdout)

    except subprocess.TimeoutExpired:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        json.dump({
            "stdout": "",
            "stderr": f"Timeout nach {timeout} Sekunden",
            "exit_code": -1,
            "command": command,
            "execution_time_ms": elapsed_ms,
        }, sys.stdout)
        sys.exit(1)

    except Exception as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        json.dump({
            "stdout": "",
            "stderr": f"Ausführungsfehler: {str(e)}",
            "exit_code": -1,
            "command": command,
            "execution_time_ms": elapsed_ms,
        }, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
