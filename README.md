# agent-tools

A standardized tool library for AI agents. Works with any agent framework that supports OpenAI-compatible function calling.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  Your Agent Framework                               │
│  (selects agent + task)                             │
└──────────┬──────────────────────────────────────────┘
           │ API call with tools=[]
           ▼
┌─────────────────────────────────────────────────────┐
│  LLM (local or cloud)                              │
│  (generates tool_calls)                             │
└──────────┬──────────────────────────────────────────┘
           │ tool_call: {"name": "read_file", "arguments": {...}}
           ▼
┌─────────────────────────────────────────────────────┐
│  Tool Server (FastAPI, Port 8800)                   │
│                                                     │
│  GET  /tools          → tool definitions            │
│  GET  /tools?agent=   → filtered by agent           │
│  GET  /tools?category=→ filtered by category        │
│  POST /execute        → run a tool                  │
│  POST /promote        → change maturity level       │
│  GET  /health         → server status               │
│                                                     │
│  Scans tools/**/tool.yaml on startup                │
│  Supports multiple tool paths (override logic)      │
│  Validates input with Pydantic                      │
│  Checks permissions per agent                       │
│  Runs tools as subprocesses with timeout             │
│  Returns structured JSON                            │
└─────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Install dependencies
pip install fastapi uvicorn pydantic pyyaml

# Start the server
uvicorn server.tool_server:app --port 8800 --reload

# List all tools
curl http://localhost:8800/tools | jq

# Execute a tool
curl -X POST http://localhost:8800/execute \
  -H "Content-Type: application/json" \
  -d '{"tool_name":"system_info","arguments":{},"agent":"reader"}' | jq

# Health check
curl http://localhost:8800/health | jq
```

## Built-in Tools

| Tool | Category | Permission | Description |
|------|----------|------------|-------------|
| read_file | filesystem | read | Read file contents |
| write_file | filesystem | write | Write to a file with optional backup |
| list_directory | filesystem | read | List directory contents with metadata |
| search_files | filesystem | read | Search files with ripgrep |
| git_status | git | read | Show repository status |
| git_diff | git | read | Show diffs |
| git_commit | git | write | Create commits |
| git_log | git | read | View commit history |
| system_info | system | read | CPU, RAM, disk info |
| weather_current | weather | read | Current weather via Open-Meteo |
| weather_forecast | weather | read | Multi-day forecast via Open-Meteo |

## Adding Your Own Tools

1. Create a directory: `tools/<category>/<tool_name>/`
2. Write `tool.yaml` with the tool schema
3. Write `run.sh` (shell) or `run.py` (python) — reads JSON from stdin, writes JSON to stdout
4. Write `test_tool.py`
5. Validate: `python scripts/validate_all.py`

### tool.yaml Example

```yaml
name: my_tool
version: "1.0.0"
category: my_category
description: "What this tool does"
permission_level: read        # read | write | execute | admin
maturity: stable              # stable | beta | experimental

parameters:
  type: object
  properties:
    path:
      type: string
      description: "File path"
  required:
    - path

execution:
  type: shell                 # shell | python
  entrypoint: run.sh
  timeout_seconds: 30

tags:
  - my-tag
```

The `parameters` field uses the OpenAI function calling schema directly — no mapping needed.

## Private Tool Overrides

You can maintain a separate repository with private tools that override the public ones:

```yaml
# my-private-tools/config/tool_server.yaml
tool_paths:
  - "../agent-tools/tools"    # Public tools (scanned first)
  - "./tools"                 # Private tools (override on name collision)

policies_path: "./policies"   # Your agent definitions
```

Start with your private config:

```bash
TOOL_SERVER_CONFIG=~/repos/my-private-tools/config/tool_server.yaml \
  uvicorn server.tool_server:app --port 8800
```

Later paths override earlier ones. If `weather_current` exists in both repos, your private version wins.

## Configuration

The server loads configuration from (in order):

1. `TOOL_SERVER_CONFIG` environment variable
2. `config/tool_server.yaml` in the current directory
3. Built-in defaults

### config/tool_server.yaml

```yaml
server:
  host: "127.0.0.1"
  port: 8800
  workers: 1

tool_paths:
  - "./tools"

policies_path: "./policies"
```

## Permission System

| Level   | Description                    |
|---------|--------------------------------|
| read    | Read-only operations           |
| write   | Can modify files/data          |
| execute | Can run commands/processes     |
| admin   | Full access, system changes    |

Agents are defined in `policies/agents.yaml` with their allowed permission levels and visible maturity stages.

## Maturity System

| Level         | Visible to                | Description prefix   |
|---------------|---------------------------|----------------------|
| stable        | All agents (by level)     | (none)               |
| beta          | All agents (by level)     | `[BETA] `            |
| experimental  | Only: tester, coordinator | `[EXPERIMENTAL] `    |

The maturity prefix is added to the tool description so the LLM knows how much to trust the result.

## I/O Convention

Every tool reads JSON from **stdin** and writes JSON to **stdout**:

```bash
# Shell tool
INPUT=$(cat)
PATH_ARG=$(echo "$INPUT" | jq -r '.path')
jq -n --arg content "$CONTENT" '{content: $content}'
```

```python
# Python tool
import json, sys
input_data = json.load(sys.stdin)
json.dump(result, sys.stdout)
```

## Integration Example

```python
import httpx, json

# 1. Get tools for an agent
tools = httpx.get("http://localhost:8800/tools?agent=reader").json()["tools"]

# 2. Send to your LLM
response = httpx.post("http://localhost:1234/v1/chat/completions", json={
    "model": "your-model",
    "messages": [...],
    "tools": tools,
})

# 3. Execute tool calls
tool_call = response.json()["choices"][0]["message"]["tool_calls"][0]
result = httpx.post("http://localhost:8800/execute", json={
    "tool_name": tool_call["function"]["name"],
    "arguments": json.loads(tool_call["function"]["arguments"]),
    "agent": "reader",
})
```

## License

MIT
