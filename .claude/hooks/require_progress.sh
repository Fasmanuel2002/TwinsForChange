#!/usr/bin/env bash
# Stop hook: Claude may not finish while a changed file is newer than progress.md.
# shortcut: only sees uncommitted changes; compare with the last commit too if work gets committed without an entry.
cd "$CLAUDE_PROJECT_DIR" || exit 0
# Claude was already asked in this turn: let it finish, so it can never loop.
[[ "$(jq -r '.stop_hook_active // false')" == "true" ]] && exit 0

changed=$(git ls-files -z --modified --others --exclude-standard | while IFS= read -r -d '' file; do
  case "$file" in (progress.md | session-handoff.md | feature_list.json) continue ;; esac
  [[ -f "$file" && "$file" -nt progress.md ]] && echo "$file"
done | sort -u | head -20)
[[ -z "$changed" ]] && exit 0

jq -n --arg files "$changed" '{decision: "block", reason: ("These files changed after the last update of progress.md:\n" + $files + "\n\nBefore finishing, update today'"'"'s entry in progress.md (what changed, files touched, checks run and their result). If the next step changed, update session-handoff.md too.")}'
