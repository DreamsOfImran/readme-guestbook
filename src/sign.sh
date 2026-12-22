#!/usr/bin/env bash
# Add the signature and push it. Each attempt starts from the latest remote branch, so a signing or
# other push that lands first is never lost or conflicted: we simply redo the update on top of it.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
readme=${GB_README:-README.md}
data=${GB_DATA_FILE:-guestbook.json}
branch=$(git rev-parse --abbrev-ref HEAD)
if [ "$branch" = HEAD ]; then
  echo "readme-guestbook: the checkout is detached; check out a branch (actions/checkout does this by default)" >&2
  exit 1
fi

git config user.name "github-actions[bot]"
git config user.email "41898283+github-actions[bot]@users.noreply.github.com"

out=$(mktemp)
attempts=5
for attempt in $(seq 1 "$attempts"); do
  git fetch -q origin "$branch"
  git reset -q --hard "origin/$branch"
  : > "$out"
  GITHUB_OUTPUT="$out" python3 "$here/guestbook.py"
  grep -qx 'action=added' "$out" || break
  git add "$readme" "$data"
  git diff --cached --quiet && break # same person, same message: nothing new to save
  git commit -qm "guestbook: add @$(sed -n 's/^login=//p' "$out")"
  git push -q origin "HEAD:$branch" && break
  if [ "$attempt" -eq "$attempts" ]; then
    echo "readme-guestbook: push rejected $attempts times; giving up" >&2
    exit 1
  fi
  sleep $((attempt * 3))
done
cat "$out" >> "${GITHUB_OUTPUT:-/dev/null}"
