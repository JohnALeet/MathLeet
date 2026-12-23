#!/bin/sh
# Shows what each Claude is working on: its Beads task, its copy of the code and the files it touched last. Only looks, changes nothing.
#   app/agents.command          keeps refreshing until you close it     app/agents.command once
cd "$(dirname "$0")/.." || exit 1
main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")
look() {
  printf 'Who is working on what   %s\n\nBEADS: claimed right now\n' "$(date +%H:%M:%S)"
  (cd "$main" && bd list --status=in_progress --json 2>/dev/null) | python3 -c '
import json, sys
try: rows = json.load(sys.stdin)
except ValueError: rows = []
who = {"John": "Lead Claude"}
for r in rows: print("  %-14s %s  %s" % (who.get(r.get("assignee"), r.get("assignee") or "?"), r["id"], r["title"]))
if not rows: print("  nothing")'
  git worktree list --porcelain | sed -n 's/^worktree //p' | while IFS= read -r copy; do
    printf '\n%s  (branch %s)\n  last saved: %s\n' "$(basename "$copy")" "$(git -C "$copy" branch --show-current)" "$(git -C "$copy" log -1 --format='%s, %cr' | cut -c1-90)"
    (cd "$copy" && git status --porcelain -uall | cut -c4- | while IFS= read -r f; do [ -f "$f" ] && printf '%s\t%s\t%s\n' "$(stat -f %m "$f")" "$(wc -l < "$f" | tr -d ' ')" "$f"; done | sort -rn | head -6 |
      awk -F'\t' -v now="$(date +%s)" '{ s = now - $1; t = s < 60 ? s " s" : int(s / 60) " min"; printf "  %-34s %5s lines   changed %s ago\n", $3, $2, t }')
  done
}
[ "$1" = once ] && { look; exit; }
while :; do shown=$(look); clear; printf '%s\n\nRefreshes every 5 seconds. Close this window when you have seen enough.\n' "$shown"; sleep 5; done
