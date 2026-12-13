#!/usr/bin/env python3
"""End-to-end local P2P smoke test for Agent Connect + Loop Core. Uses temporary homes only."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
ac_exe = root / "plugins/agent-connect/bin/agent-connect"
loop_exe = root.parent / "local/target/debug/loop"
if not loop_exe.is_file():
    loop_exe = root.parent / "local/target/release/loop"


def loop_cli(directory, *args):
    process = subprocess.run(
        [loop_exe, "--dir", directory, "--json", *args],
        capture_output=True,
        text=True,
        timeout=25,
        env=env,
        cwd=directory,
    )
    if process.returncode:
        raise RuntimeError(f"loop {args[0]} failed: {process.stderr}")
    return json.loads(process.stdout)


def ac_cli(directory, *args):
    process = subprocess.run(
        [ac_exe, "--dir", directory, "--json", *args],
        capture_output=True,
        text=True,
        timeout=25,
        env=env,
        cwd=directory,
    )
    if process.returncode:
        raise RuntimeError(f"agent-connect {args[0]} failed: {process.stderr}")
    return json.loads(process.stdout)


def tool(agent, name, **inputs):
    frames = [
        {
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "fixture", "version": "1"},
            },
        },
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {"name": name, "arguments": inputs}},
    ]
    text = "".join(json.dumps(dict(v, jsonrpc="2.0")) + "\n" for v in frames)
    out = subprocess.run(
        [ac_exe, "--dir", laptop, "mcp", "--agent", agent],
        capture_output=True,
        input=text,
        text=True,
        timeout=25,
        check=True,
        env=env,
        cwd=laptop,
    )
    return json.loads(out.stdout.splitlines()[-1])["result"]


with tempfile.TemporaryDirectory(prefix="agent-connect-") as temp:
    env = dict(os.environ, HOME=temp, LOOP_DIR=temp, LOOP_IROH_RELAY_URL="")
    laptop, server = Path(temp) / "laptop", Path(temp) / "studio"
    laptop.mkdir()
    server.mkdir()
    try:
        for d in [laptop, server]:
            loop_cli(d, "up", "--name", d.name, "--no-relay")
            loop_cli(d, "expose", "cmd", "hello", "--no-args", "--", "/bin/echo", d.name)
        loop_cli(laptop, "network", "create")
        ticket = loop_cli(laptop, "network", "invite", "studio")["ticket"]
        loop_cli(server, "network", "join", ticket, "--no-relay")
        loop_cli(server, "expose", "cmd", "private", "--no-args", "--", "/bin/echo", "hidden")
        loop_cli(laptop, "allow", "studio", "--only", "hello")
        ac_cli(laptop, "agents", "add", "reader", "--only", "hello,studio/hello", "--ttl", "2m")
        cfg = ac_cli(laptop, "agents", "config", "reader")
        assert cfg["mcpServers"]["agent-connect"]["args"][-1] == "reader"
        access = tool("reader", "list_access")["structuredContent"]
        assert {t["id"] for t in access["actions"]} == {"studio/hello", "laptop/hello"}, access
        for host in ["studio", "laptop"]:
            result = tool("reader", "run_action", action=host + "/hello")
            assert result["structuredContent"]["stdout"].strip() == host, result
        assert tool("reader", "run_action", action="studio/private")["isError"]
        ac_cli(laptop, "agents", "revoke", "reader")
        assert tool("reader", "list_access")["isError"]
        loop_cli(laptop, "down")
        print("Hybrid Agent Connect + Loop Core smoke test passed.")
    finally:
        for d in [laptop, server]:
            subprocess.run([loop_exe, "--dir", d, "down"], capture_output=True, env=env, timeout=10)
