# Agent Connect (Loop)

**Installable Loop MCP plugin for AI agents — with one-click Loop OAuth sign-in.**

Agent Connect is a standalone package separate from [Loop Core](https://github.com/mattsegura/loop). Loop Core stays strictly the encrypted P2P capability pipe (`loop`), while Agent Connect packages the Loop MCP server for Codex, Claude Code, and other MCP clients and adds **Loop OAuth** as a zero-friction way to sign in.

## Install the plugin

Build the native packages:

```sh
python3 scripts/package.py
```

Pass `--release` for an optimized build or `--offline` with cached Rust crates.

- **Codex:**
  ```sh
  codex plugin marketplace add "$PWD"
  codex plugin add agent-connect@agent-connect
  ```
- **Claude Code:**
  ```sh
  claude --plugin-dir "$PWD/plugins/claude/agent-connect"
  ```

## Sign in & manage access

```sh
# Sign in with your Loop account (OAuth 2.1 PKCE), start the local daemon, and authorize Codex & Claude Code
agent-connect login
agent-connect login --agents codex,claude --only storage,studio/uptime --ttl 1h
agent-connect status
agent-connect logout

# Interactive owner setup wizard (Sign in with Loop OAuth, Connect, Share, My agents)
agent-connect setup

# Grant an agent explicitly selected tools (no unrestricted trust mode)
agent-connect agents add reader --only storage,studio/uptime --ttl 1h
agent-connect agents config reader
agent-connect agents list
agent-connect agents revoke reader

# Run the stdio MCP server directly
agent-connect mcp --agent assistant
```

## MCP Tools

- `connection_status` — check Loop OAuth sign-in, daemon status, and agent access.
- `list_computers`, `list_access`, `check_connection`, `find_actions`, `get_action`, `run_action` — discover and invoke explicitly authorized commands and `--mcp` servers via `loop-pipe`.

## Trust Boundaries

- **OAuth credentials** are stored with `0600` permissions in `<loop-dir>/agent-connect/auth.json` and passed to HTTPS requests over stdin (never CLI arguments or MCP output).
- **Scoped agent profiles only** — every local agent profile requires explicitly selected, endpoint-pinned tools (`--only`), optional TTL, and instant revocation. Unrestricted "Trust an agent" / shell access is not exposed.
- **Loop Core (`../local`)** remains decoupled — no plugin code, setup wizard, or MCP server is compiled into the `loop` binary.
