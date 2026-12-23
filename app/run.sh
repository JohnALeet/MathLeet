#!/bin/sh
# Starts the page server, opens the home page, and runs Claude Code. Everything stops when Claude exits.
cd "$(dirname "$0")/.." || exit 1
command -v claude >/dev/null || { echo "Claude Code isn't installed: see https://claude.com/claude-code"; exit 1; }
python3 app/server.py &
server=$!
trap 'kill $server 2>/dev/null; rm -f data/server-url' EXIT
trap 'exit 130' TERM HUP
trap '' INT   # Ctrl-C belongs to Claude, not to this script
sleep 0.7
python3 app/server.py --open home
claude "${1:-/desk}"   # with no command, the desk camera comes on by itself
