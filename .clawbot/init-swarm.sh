#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <target-repo-path>" >&2
  exit 1
fi

SRC_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="$(cd "$1" && pwd)"

if [[ ! -d "$TARGET/.git" ]]; then
  echo "[init-swarm] target must be a git repo: $TARGET" >&2
  exit 2
fi

mkdir -p "$TARGET/.clawbot"

# Copy template excluding runtime-heavy dirs/files
rsync -a \
  --exclude 'logs/' \
  --exclude 'worktrees/' \
  --exclude 'queue/*.jsonl' \
  --exclude 'metrics/*.md' \
  --exclude 'metrics/*.json' \
  "$SRC_ROOT/.clawbot/" "$TARGET/.clawbot/"

# Ensure minimal baseline state files exist
[[ -f "$TARGET/.clawbot/active-tasks.json" ]] || echo '{"tasks":[]}' > "$TARGET/.clawbot/active-tasks.json"
[[ -f "$TARGET/.clawbot/queue/backlog.json" ]] || echo '{"items":[]}' > "$TARGET/.clawbot/queue/backlog.json"
[[ -f "$TARGET/.clawbot/routing-overrides.json" ]] || echo '{"overrides":{}}' > "$TARGET/.clawbot/routing-overrides.json"
[[ -f "$TARGET/.clawbot/queue/approval-callbacks.state.json" ]] || echo '{"offset":0}' > "$TARGET/.clawbot/queue/approval-callbacks.state.json"
[[ -f "$TARGET/.clawbot/queue/approval-notify-state.json" ]] || echo '{"sentTaskIds":[]}' > "$TARGET/.clawbot/queue/approval-notify-state.json"

# Make scripts executable
find "$TARGET/.clawbot" -type f \( -name "*.py" -o -name "*.sh" \) -print0 | xargs -0 chmod +x

echo "[init-swarm] installed .clawbot into $TARGET"
echo "[init-swarm] next: (cd $TARGET && ./.clawbot/bootstrap.sh)"
