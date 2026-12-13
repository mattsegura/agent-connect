#!/usr/bin/env python3
"""Assemble Agent Connect native plugin packages for Codex and Claude Code."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
core_root = root.parent / "local"
parser = argparse.ArgumentParser()
parser.add_argument("--release", action="store_true")
parser.add_argument("--offline", action="store_true")
options = parser.parse_args()

build = ["cargo", "build", "--bin", "agent-connect"]
if options.release:
    build.append("--release")
if options.offline:
    build.append("--offline")
env = os.environ.copy()
env.setdefault("CARGO_PROFILE_DEV_DEBUG", "0")
env.setdefault("CARGO_PROFILE_DEV_INCREMENTAL", "false")
subprocess.run(build, cwd=root, check=True, timeout=600, env=env)
binary = root / "target" / ("release" if options.release else "debug") / "agent-connect"

codex = root / "plugins/agent-connect"
claude = root / "plugins/claude/agent-connect"

interface = {
    "displayName": "Agent Connect — Loop",
    "shortDescription": "Loop MCP with OAuth sign-in",
    "longDescription": (
        "Connect your AI agent to the commands and MCP tools you share across your computers "
        "through Loop, with one-click Loop OAuth sign-in or local pairing."
    ),
    "developerName": "Matthew Segura",
    "category": "Developer Tools",
    "defaultPrompt": [
        "Check my Loop connection status.",
        "Which computers and tools can I use?",
        "Check the available storage on my computer.",
    ],
}
metadata = {
    "name": "agent-connect",
    "version": "0.1.0",
    "description": "Loop MCP plugin for AI agents with one-click Loop OAuth sign-in.",
    "author": {"name": "Matthew Segura"},
    "homepage": "https://useloop.sh",
    "license": "AGPL-3.0-only",
}
base = "https://agent-plugins.org/schemas/1.0.0/"


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def server(agent: str, variable: str) -> dict:
    return {
        "mcpServers": {
            "agent-connect": {
                "type": "stdio",
                "command": "${" + variable + "}/bin/agent-connect",
                "args": ["mcp", "--agent", agent],
            }
        }
    }


write(
    codex / "plugin.json",
    {
        "$schema": base + "plugin.schema.json",
        **metadata,
        "extensions": {"com.openai": {"interface": interface}},
    },
)
write(
    codex / ".codex-plugin/plugin.json",
    {
        **metadata,
        "interface": interface,
        "mcpServers": "./.mcp.json",
        "skills": "./skills/",
    },
)
write(
    codex / "mcp.json",
    {"$schema": base + "mcp.schema.json", **server("codex", "PLUGIN_ROOT")},
)
write(codex / ".mcp.json", server("codex", "PLUGIN_ROOT"))

write(
    root / ".agents/plugins/marketplace.json",
    {
        "name": "agent-connect",
        "interface": {"displayName": "Agent Connect (Loop)"},
        "plugins": [
            {
                "name": "agent-connect",
                "source": {"source": "local", "path": "./plugins/agent-connect"},
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_INSTALL",
                },
                "category": interface["category"],
            }
        ],
    },
)

write(claude / ".claude-plugin/plugin.json", metadata)
write(claude / ".mcp.json", server("claude", "CLAUDE_PLUGIN_ROOT"))
write(
    root / ".claude-plugin/marketplace.json",
    {
        "name": "agent-connect",
        "owner": {"name": "Matthew Segura"},
        "plugins": [
            {
                "name": "agent-connect",
                "source": "./plugins/claude/agent-connect",
                "description": metadata["description"],
            }
        ],
    },
)

skill_src = root / "skills/agent-connect/SKILL.md"
for folder in [codex, claude]:
    skill_dst = folder / "skills/agent-connect/SKILL.md"
    skill_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(skill_src, skill_dst)

    dest = folder / "bin/agent-connect"
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = dest.with_name("agent-connect.new")
    shutil.copy2(binary, staging)
    staging.replace(dest)

    for name in ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"]:
        src = root / name if (root / name).is_file() else core_root / name
        if src.is_file():
            shutil.copyfile(src, folder / name)
    print(folder.relative_to(root))
