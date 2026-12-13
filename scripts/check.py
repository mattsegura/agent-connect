#!/usr/bin/env python3
"""Offline package checks for Agent Connect. Only uses throwaway data directories."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import yaml

root = Path(__file__).resolve().parents[1]
market = json.loads((root / ".agents/plugins/marketplace.json").read_text())
assert market["plugins"][0]["source"]["path"] == "./plugins/agent-connect"
codex = root / "plugins/agent-connect"
claude = root / "plugins/claude/agent-connect"
meta = json.loads((codex / "plugin.json").read_text())
assert meta["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
interface = meta["extensions"]["com.openai"]["interface"]
assert len(interface["shortDescription"]) <= 30
assert json.loads((codex / ".codex-plugin/plugin.json").read_text())["interface"] == interface
assert json.loads((claude / ".claude-plugin/plugin.json").read_text())["name"] == "agent-connect"


def message(method, key, **params):
    request = {"jsonrpc": "2.0", "method": method, "params": params}
    if key is not None:
        request["id"] = key
    return json.dumps(request)


lines = [
    "invalid json",
    message("tools/list", 0),
    message(
        "initialize",
        1,
        protocolVersion="2025-06-18",
        capabilities={},
        clientInfo={"name": "fixture", "version": "1"},
    ),
    message("notifications/initialized", None),
    message("ping", "ping"),
    message("tools/list", 2),
    message("tools/call", 3, name="list_access", arguments={}),
    message("tools/call", 4, name="run_action", arguments={"action": "studio/storage", "agent": "admin"}),
    message("tools/call", 5, name="remove_access", arguments={}),
    message("tools/call", 7, name="connection_status", arguments={}),
    message("unknown", 6),
]

for folder, config, var, agent in [
    (codex, "mcp.json", "PLUGIN_ROOT", "codex"),
    (codex, ".mcp.json", "PLUGIN_ROOT", "codex"),
    (claude, ".mcp.json", "CLAUDE_PLUGIN_ROOT", "claude"),
]:
    skill = (folder / "skills/agent-connect/SKILL.md").read_text()
    header = yaml.safe_load(skill.split("---", 2)[1])
    assert header["name"] == "agent-connect" and header["description"].strip()
    server = json.loads((folder / config).read_text())["mcpServers"]["agent-connect"]
    exe = Path(server["command"].replace("${" + var + "}", str(folder)))
    assert server["args"] == ["mcp", "--agent", agent] and exe.is_file()
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "LOOP_DIR": tmp, "HOME": tmp}
        result = subprocess.run(
            [str(exe), *server["args"]],
            input="\n".join(lines) + "\n",
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        assert not list(Path(tmp).iterdir()), "unapproved MCP must not create state"
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(replies) == len(lines) - 1
    r = {v["id"]: v for v in replies}
    assert r[None]["error"]["code"] == -32700 and r[0]["error"]["code"] == -32002
    assert r[1]["result"]["protocolVersion"] == "2025-06-18" and r["ping"]["result"] == {}
    assert {t["name"] for t in r[2]["result"]["tools"]} == {
        "connection_status",
        "list_computers",
        "list_access",
        "check_connection",
        "find_actions",
        "get_action",
        "run_action",
    }
    for key in (3, 4, 5):
        assert r[key]["result"]["isError"]
    assert not r[7]["result"]["isError"]
    assert r[7]["result"]["structuredContent"]["ok"] is True
    assert "No access for " + agent in r[3]["result"]["structuredContent"]["message"]
    assert "invalid input" in r[4]["result"]["structuredContent"]["message"]
    assert r[6]["error"]["code"] == -32601
    print(agent, config, "OK — handshake, seven tools, unapproved access, invalid requests")
