#!/bin/sh
# A second Claude that works only on the app: make helper, or make helper NAME=readme.
# It gets its own copy of the code beside this folder, on its own branch, so it can't disturb this one.
name="${1:-helper}"
case "$name" in *[!a-z0-9-]*|-*) echo "Use small letters, digits and dashes for the name."; exit 1;; esac
cd "$(dirname "$0")/.." || exit 1
root=$(pwd -P)
if [ -f "$(git rev-parse --git-dir)/helper" ]; then echo "This is a helper's copy already. Run make helper in the main folder."; exit 1; fi
command -v claude >/dev/null || { echo "Claude Code isn't installed."; exit 1; }
main=$(git branch --show-current)
[ -n "$main" ] || { echo "Switch to a branch first."; exit 1; }
copy="$root-$name"

if [ -d "$copy" ]; then
  [ "$(git -C "$copy" branch --show-current 2>/dev/null)" = "$name" ] || { echo "$copy is something else, so I left it alone. Choose another NAME."; exit 1; }
  # Catch up with the main folder when nothing of the helper's is in the way.
  if [ -z "$(git -C "$copy" status --porcelain)" ] && git -C "$copy" merge -q --ff-only "$main" 2>/dev/null; then echo "The helper's copy is up to date with $main."
  else echo "The helper has work of its own that isn't in $main yet. It carries on from there."; fi
else
  if git show-ref -q --verify "refs/heads/$name"; then git worktree add -q "$copy" "$name" || exit 1
  else git worktree add -q -b "$name" "$copy" || exit 1; fi
  echo "Made a separate copy in $copy, on the branch $name."
fi
[ -z "$(git status --porcelain)" ] || echo "Note: changes here that aren't committed yet are not in the helper's copy."

touch "$(git -C "$copy" rev-parse --absolute-git-dir)/helper"   # home/study.py looks for this, so a helper leaves the camera alone
cd "$copy" && make -s -j3 build || exit 1
BEADS_ACTOR="$name" exec claude --name "Math_Reps $name" "Read docs/WORKER.md and follow it. First show me the open tasks, say which one you would take, and wait for my yes."
