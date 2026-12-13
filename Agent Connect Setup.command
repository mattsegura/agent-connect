#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec ./plugins/agent-connect/bin/agent-connect setup "$@"
