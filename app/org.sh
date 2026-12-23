#!/bin/sh
# The chain of agents: org.sh it | senior | orchestrator     (make it, make senior, make orchestrator)
# Each role is a fork of the one before it, so it starts out knowing what that one knew. The same command later goes back to the same session.
#   org.sh new ROLE    a new session for this role, from its parent as it is now. The old one stays in /resume.
#   org.sh list        which roles have a session
cd "$(dirname "$0")/.." || exit 1
mkdir -p org   # sessions and SYSTEM.md belong to this Mac, so git leaves them out
again=; if [ "$1" = new ]; then again=1; shift; fi
role=$1
case "$role" in
  it) parent=;; senior) parent=it;; orchestrator) parent=senior;;
  list) for r in it senior orchestrator; do if [ -f "org/$r.session" ]; then echo "$r: $(cat "org/$r.session")"; else echo "$r: not started"; fi; done; exit;;
  *) sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 1;;
esac
command -v claude >/dev/null || { echo "Claude Code isn't installed."; exit 1; }
export MATHREPS_ROLE="$role" BEADS_ACTOR="$role"   # home/study.py reads the first, so this session leaves the camera to the coach
if [ -f "org/$role.session" ] && [ -z "$again" ]; then exec claude --resume "$(cat "org/$role.session")"; fi
if [ -n "$parent" ]; then
  [ -f "org/$parent.session" ] || { echo "Start the parent first: app/org.sh $parent"; exit 1; }
  [ -s org/SYSTEM.md ] || { echo "The IT engineer hasn't written org/SYSTEM.md yet. Let it finish first: there is nothing to inherit before that."; exit 1; }
fi
id=$(uuidgen | tr 'A-Z' 'a-z')
first="$(cat "docs/roles/$role.md")

Start now. Then tell me in a few plain lines what you found and what you would do first, and wait for my yes."
echo "$id" > "org/$role.session"
if [ -n "$parent" ]; then exec claude --resume "$(cat "org/$parent.session")" --fork-session --session-id "$id" --name "Math_Reps $role" "$first"
else exec claude --session-id "$id" --name "Math_Reps $role" "$first"; fi
