// Copyright (c) 2026 Matthew Segura — SPDX-License-Identifier: AGPL-3.0-only
// `agent-connect`: Standalone hybrid Loop plugin for AI agents.
// Combines one-click Loop OAuth sign-in with direct local P2P MCP via `loop-pipe`.

mod auth;
mod mcp;
mod profiles;
mod setup;

use std::path::{Path, PathBuf};
use std::process::ExitCode;

use anyhow::{anyhow, bail, Result};
use loop_pipe::client::rpc_call;
use loop_pipe::daemon::{run_daemon, DaemonOptions};
use loop_pipe::identity::default_data_dir;
use loop_pipe::protocol::{DaemonData, DaemonRequest};
use serde::Serialize;

pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub fn print_json<T: Serialize>(value: &T) {
    if let Ok(s) = serde_json::to_string_pretty(value) {
        println!("{s}");
    }
}

pub fn env_relay_url() -> Option<String> {
    std::env::var("LOOP_IROH_RELAY_URL")
        .ok()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
}

pub fn reserve_operation(dir: &Path, id: &str) -> Result<()> {
    let operations = dir.join("operations");
    if !dir.is_dir() {
        bail!("Loop data directory unavailable. Check Loop status.");
    }
    loop_pipe::sys::ensure_private_dir(&operations)?;
    let path = operations.join(loop_pipe::identity::sha256_hex(id.as_bytes()));
    match std::fs::File::create_new(path) {
        Ok(_) => Ok(()),
        Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
            bail!("Operation ID already used. Verify the previous outcome before issuing another operation")
        }
        Err(e) => Err(e.into()),
    }
}

fn help_text() -> &'static str {
    "\
agent-connect — Loop MCP plugin for AI agents (with Loop OAuth sign-in)

Usage:
  agent-connect [--dir <dir>] [--json] <command> [options]

  agent-connect login [--agents codex,claude] [--only <tools>] [--ttl <dur>] [--origin <url>] [--device] [--no-open]
  agent-connect logout
  agent-connect status
  agent-connect mcp [--agent <name>]
  agent-connect setup [--check | --no-relay]
  agent-connect agents list
  agent-connect agents config <name>
  agent-connect agents add <name> --only <tool,computer/tool> [--ttl <dur>]
  agent-connect agents revoke <name>
  agent-connect version

Notes:
  - Sign in with Loop OAuth (`agent-connect login`) or pair machines locally via `agent-connect setup`.
  - Runs the Loop MCP server over stdio backed directly by Loop Core (`loop-pipe`).
"
}

fn split_global_flags(raw: &[String]) -> Result<(PathBuf, bool, Vec<String>)> {
    let mut data_dir = default_data_dir();
    let mut json = false;
    let mut rest = Vec::new();
    let mut passthrough = false;
    let mut i = 0;

    while i < raw.len() {
        let a = &raw[i];
        if passthrough {
            rest.push(a.clone());
            i += 1;
            continue;
        }
        if a == "--" {
            passthrough = true;
            rest.push(a.clone());
            i += 1;
            continue;
        }
        if a == "--dir" {
            let val = raw
                .get(i + 1)
                .ok_or_else(|| anyhow!("--dir requires a path"))?;
            data_dir = PathBuf::from(val);
            i += 2;
            continue;
        }
        if let Some(val) = a.strip_prefix("--dir=") {
            data_dir = PathBuf::from(val);
            i += 1;
            continue;
        }
        if a == "--json" {
            json = true;
            i += 1;
            continue;
        }
        rest.push(a.clone());
        i += 1;
    }

    Ok((data_dir, json, rest))
}

async fn handle_status(data_dir: &Path, json_mode: bool) -> Result<i32> {
    let cloud = auth::status_json(data_dir);
    let local = match rpc_call(data_dir, &DaemonRequest::Status).await {
        Ok(DaemonData::Status(st)) => serde_json::json!({
            "online": true,
            "name": st.name,
            "deviceId": st.device_id,
            "endpointId": st.endpoint_id,
            "pluginReady": st.plugin_ready,
            "peers": st.peer_count,
            "targets": st.target_count,
        }),
        Err(_) => serde_json::json!({
            "online": false,
        }),
        Ok(_) => serde_json::json!({ "online": false }),
    };

    let report = serde_json::json!({
        "ok": true,
        "version": VERSION,
        "auth": cloud,
        "local": local,
    });

    if json_mode {
        print_json(&report);
    } else {
        if report["auth"]["signedIn"] == true {
            let origin = report["auth"]["origin"].as_str().unwrap_or("https://useloop.sh");
            println!("Loop sign-in (OAuth): Signed in ({origin})");
        } else {
            println!("Loop sign-in (OAuth): Not signed in (run `agent-connect login`)");
        }
        if report["local"]["online"] == true {
            let name = report["local"]["name"].as_str().unwrap_or("local");
            let dev = report["local"]["deviceId"].as_str().unwrap_or("");
            println!("Loop daemon:          Online · {name} ({dev})");
        } else {
            println!("Loop daemon:          Offline (start with `loop up` or `agent-connect setup`)");
        }
    }
    Ok(0)
}

async fn handle_internal_up(data_dir: PathBuf, args: &[String]) -> Result<i32> {
    let mut name: Option<String> = None;
    let mut foreground = false;
    let mut relay_url: Option<String> = env_relay_url();
    let mut no_relay = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--name" => {
                let val = args
                    .get(i + 1)
                    .ok_or_else(|| anyhow!("--name requires a value"))?;
                name = Some(val.clone());
                i += 2;
            }
            "--foreground" => {
                foreground = true;
                i += 1;
            }
            "--relay-url" => {
                let val = args
                    .get(i + 1)
                    .ok_or_else(|| anyhow!("--relay-url requires a value"))?;
                relay_url = Some(val.clone());
                i += 2;
            }
            "--no-relay" => {
                no_relay = true;
                i += 1;
            }
            other => bail!("Unknown option for `up`: {other}"),
        }
    }

    if !foreground {
        bail!("Use `loop up` to manage the Loop Core daemon directly, or `agent-connect setup`.");
    }

    run_daemon(DaemonOptions {
        data_dir,
        name,
        relay_url,
        no_relay,
    })
    .await?;
    Ok(0)
}

async fn run() -> Result<i32> {
    let raw: Vec<String> = std::env::args().skip(1).collect();
    let (data_dir, json_mode, rest) = split_global_flags(&raw)?;

    let Some((cmd, args)) = rest.split_first() else {
        print!("{}", help_text());
        return Ok(0);
    };

    match cmd.as_str() {
        "-h" | "--help" | "help" => {
            print!("{}", help_text());
            Ok(0)
        }
        "-V" | "--version" | "version" => {
            if json_mode {
                print_json(&serde_json::json!({ "name": "agent-connect", "version": VERSION }));
            } else {
                println!("agent-connect {VERSION}");
            }
            Ok(0)
        }
        "login" => auth::cmd_login(&data_dir, args, json_mode).await,
        "logout" => auth::cmd_logout(&data_dir, args, json_mode).await,
        "status" => {
            if !args.is_empty() {
                bail!("Usage: agent-connect status");
            }
            handle_status(&data_dir, json_mode).await
        }
        "mcp" => mcp::serve(&data_dir, args, json_mode).await,
        "agents" => profiles::command(&data_dir, args, json_mode).await,
        "setup" => setup::wizard(&data_dir, args, json_mode).await,
        "up" => handle_internal_up(data_dir, args).await,
        other => bail!("Unknown command: {other}. Run `agent-connect --help`."),
    }
}

#[tokio::main]
async fn main() -> ExitCode {
    match run().await {
        Ok(code) => ExitCode::from(code.clamp(0, 255) as u8),
        Err(err) => {
            eprintln!("error: {err:#}");
            ExitCode::from(1)
        }
    }
}
