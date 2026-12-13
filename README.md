# Agent Connect

Agent Connect is a minimal MCP plugin that connects AI agents to your [Loop](https://github.com/mattsegura/loop).

Loop only exposes what is already installed on your machines — CLI commands, stdio MCP servers, A2A adapters, or local services. Agent Connect brings those primitives into Codex, Claude Code, and any MCP client, with Loop OAuth as a frictionless way to sign in.

Agent Connect ships with barebones defaults and intentionally skips pre-built integrations, starter tools, and unrestricted agent trust. Expose what you already run with `loop expose`, and grant an agent only the exact tools you choose.

Use it as a native plugin in Codex or Claude Code, run it as a standalone stdio MCP server, or manage scoped agent access from the CLI.

## Getting started

Build the binary and assemble the Codex and Claude Code plugin packages:

```sh
git clone https://github.com/mattsegura/agent-connect.git
cd agent-connect
python3 scripts/package.py --release
```

Add the plugin to your agent:

```sh
# Codex
codex plugin marketplace add "$PWD"
codex plugin add agent-connect@agent-connect

# Claude Code
claude --plugin-dir "$PWD/plugins/claude/agent-connect"
```

## Sign in and grant tools

Expose any installed command or stdio MCP server on your machine using [Loop Core](https://github.com/mattsegura/loop):

```sh
loop expose cmd git --allow-subcmds status,diff,log -- git
loop expose pipe fs --mcp -- npx -y @modelcontextprotocol/server-filesystem /data
```

Sign in with Loop OAuth and authorize your agents for the tools you choose:

```sh
agent-connect login
```

Or grant tools explicitly from the CLI:

```sh
agent-connect agents add codex --only git,studio/fs --ttl 1h
agent-connect agents list
agent-connect agents revoke codex
```

## Commands

| Command | Purpose |
| --- | --- |
| `agent-connect login` | Sign in with Loop OAuth 2.1 (PKCE or `--device`), start the local daemon, and authorize selected tools |
| `agent-connect logout` | Revoke the OAuth token and clear local credentials |
| `agent-connect status` | Show Loop OAuth sign-in state and local daemon status |
| `agent-connect mcp [--agent <name>]` | Run the stdio MCP server for an agent profile |
| `agent-connect setup` | Interactive terminal setup for OAuth, local pairing, sharing, and agent profiles |
| `agent-connect agents <list\|add\|config\|revoke>` | Manage endpoint-pinned, scoped agent profiles |

## MCP tools

| Tool | Purpose |
| --- | --- |
| `connection_status` | Check Loop OAuth sign-in, daemon status, and agent authorization |
| `list_computers` | List computers in My Loop and Shared with me |
| `list_access` | Inspect this agent's active grants and expiration |
| `check_connection` | Check reachability and approval state for a computer |
| `find_actions` | Search authorized commands and MCP servers |
| `get_action` | Inspect arguments or list tools exposed by an authorized MCP server |
| `run_action` | Run an authorized command or MCP tool (supports `operationId` deduplication) |

## Trust model

- **Default-deny, scoped grants only.** Every agent profile requires explicitly selected, endpoint-pinned tools (`--only`), with optional TTL and instant revocation. Unrestricted trust and shell access are not exposed.
- **Credentials stay out of chat and argv.** OAuth tokens are stored `0600` in `<loop-dir>/agent-connect/auth.json` and passed to HTTPS requests over stdin.
- **Runtime only.** Loop Core stays completely separate — nothing in this package is compiled into `loop`.

## License

GNU Affero General Public License v3.0 (`AGPL-3.0-only`). See [LICENSE](LICENSE) and [NOTICE](NOTICE).
