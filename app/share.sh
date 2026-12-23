#!/bin/sh
# Puts a clean copy on GitHub: the files of study as main, and of game as game, without this Mac's history.     app/share.sh | app/share.sh push
# Each upload is one new commit on top of the last upload. Only John decides when to push.
cd "$(dirname "$0")/.." || exit 1
mail="50931469+JohnALeet@users.noreply.github.com" own=$(git config user.email)
export GIT_AUTHOR_NAME="John" GIT_AUTHOR_EMAIL="$mail" GIT_COMMITTER_NAME="John" GIT_COMMITTER_EMAIL="$mail"
stop() { echo "Stopped: $1. Nothing was uploaded."; exit 1; }
for b in study game; do
  git ls-tree -r --name-only "$b" | grep -iE '^(data|org|\.beads|bin)/|\.(jpe?g|heic|mov|mp4|m4a|wav|pdf)$|(^|/)\.env' && stop "$b has files that must stay here"
  git grep -nI -F -e "$own" -e "/Users/$(id -un)" "$b" -- && stop "$b names your email address or a folder of yours"
done
git merge-base --is-ancestor study game || stop "game doesn't have everything from study yet"
note() { printf '%s\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n' "$1"; [ -z "$SESSION" ] || echo "Claude-Session: $SESSION"; }
copy() {   # copy TREE TEXT PARENT...
  tree=$1 text=$2; shift 2; set -- $(printf -- '-p %s ' $(printf '%s\n' "$@" | awk 'NF && !seen[$0]++')); [ "$1" = "-p" ] && [ -z "$2" ] && set --
  note "$text" | git commit-tree "$tree^{tree}" "$@"
}
old() { git rev-parse -q --verify "refs/share/$1"; }
main=$(old main) game=$(old game)
[ -n "$main" ] && git diff --quiet "$main" study || { main=$(copy study "${NOTE:-Math_Reps, the study version}" "$main"); git update-ref refs/share/main "$main"; }
if [ -z "$game" ] || ! git diff --quiet "$game" game || ! git merge-base --is-ancestor "$main" "$game"; then game=$(copy game "${NOTE:-The game version: Great Minds on top of the study version}" "$game" "$main"); git update-ref refs/share/game "$game"; fi
git log --graph --format='%h %an <%ae> %s' refs/share/main refs/share/game | head
[ "$1" = push ] || { echo "Ready, not uploaded. app/share.sh push uploads it."; exit; }
git push github refs/share/main:refs/heads/main refs/share/game:refs/heads/game
