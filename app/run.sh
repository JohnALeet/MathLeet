#!/bin/sh
# Starts the page server, opens the home page, and runs Claude Code. Everything stops when Claude exits.
# When the MathLeet app is open, its server is used, and it stays.
# This Claude is the coach, and only coaches: home/study.py tells it so. There is one at a time.
cd "$(dirname "$0")/.." || exit 1
command -v claude >/dev/null || { echo "Claude Code isn't installed: see https://claude.com/claude-code"; exit 1; }
data="${MATHLEET_DATA:-data}"
mkdir -p "$data"
python3 home/coach.py take $$   # writes session-pid: the menu shows that a session is open
case $? in
  0) ;;
  3) echo "Your coach is already open in another window, so I left it alone. Go on there${1:+, and type $1}."; exit 0;;
  *) exit 1;;
esac
server=
finish() {
  [ -z "$server" ] || { kill "$server" 2>/dev/null && rm -f "$data/server-url"; }   # one that was refused leaves the running server's address
  [ "$(cat "$data/session-pid" 2>/dev/null)" != $$ ] || rm -f "$data/session-pid"
  bin/deskshot --new-page >/dev/null 2>&1   # no picture of the last page stays
}
trap finish EXIT
trap 'exit 130' TERM HUP
trap '' INT   # Ctrl-C belongs to Claude, not to this script
if ! python3 app/server.py --running >/dev/null; then
  python3 app/server.py &
  server=$!
  sleep 0.7
  python3 app/server.py --open home
fi
MATHLEET_COACH=1 claude "${1:-/desk}"   # with no command, the desk camera comes on by itself
