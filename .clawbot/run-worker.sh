#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   .clawbot/run-worker.sh <task-id> <base-branch> <worker-command...>
# Example:
#   .clawbot/run-worker.sh robust-001 main "codex exec --full-auto 'Implement X'"

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <task-id> <base-branch> <worker-command...>" >&2
  exit 1
fi

TASK_ID="$1"
BASE_BRANCH="$2"
shift 2
WORKER_CMD="$*"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORKTREES_DIR="$ROOT/.clawbot/worktrees"
LOG_DIR="$ROOT/.clawbot/logs"
TASKS_FILE="$ROOT/.clawbot/active-tasks.json"

mkdir -p "$WORKTREES_DIR" "$LOG_DIR"

BRANCH="feat/${TASK_ID}"
WORKTREE_PATH="$WORKTREES_DIR/$TASK_ID"
LOG_FILE="$LOG_DIR/$TASK_ID.log"

if ! command -v jq >/dev/null 2>&1; then
  echo "ERROR: jq required" >&2
  exit 1
fi

# Ensure clean worktree path
if [[ -d "$WORKTREE_PATH/.git" || -d "$WORKTREE_PATH" ]]; then
  git -C "$ROOT" worktree remove "$WORKTREE_PATH" --force >/dev/null 2>&1 || true
  rm -rf "$WORKTREE_PATH"
fi

# Create/reset branch from base
if git -C "$ROOT" show-ref --verify --quiet "refs/heads/$BRANCH"; then
  git -C "$ROOT" branch -D "$BRANCH" >/dev/null 2>&1 || true
fi

git -C "$ROOT" fetch origin "$BASE_BRANCH" >/dev/null 2>&1 || true
git -C "$ROOT" worktree add "$WORKTREE_PATH" -b "$BRANCH" "$BASE_BRANCH"

# Update task metadata
NOW="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
TMP_JSON="$(mktemp)"
jq --arg id "$TASK_ID" --arg b "$BRANCH" --arg now "$NOW" '
  .tasks |= map(if .id==$id then . + {status:"running", branch:$b, updatedAt:$now, note:"Worker started in isolated worktree"} else . end)
' "$TASKS_FILE" > "$TMP_JSON"
mv "$TMP_JSON" "$TASKS_FILE"

# Run worker command in isolated worktree
{
  echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] START task=$TASK_ID branch=$BRANCH"
  echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] CMD: $WORKER_CMD"
  bash -lc "cd '$WORKTREE_PATH' && $WORKER_CMD"
  echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] END task=$TASK_ID"
} >> "$LOG_FILE" 2>&1

# If there are commits, push branch and try PR creation
if [[ -n "$(git -C "$WORKTREE_PATH" log origin/main..HEAD --oneline 2>/dev/null || true)" ]]; then
  git -C "$WORKTREE_PATH" push -u origin "$BRANCH" >> "$LOG_FILE" 2>&1 || true
  if command -v gh >/dev/null 2>&1; then
    gh -R coherenciacreativa/openclaw-swarm-starter pr create \
      --head "$BRANCH" \
      --base main \
      --title "$TASK_ID: automated worker output" \
      --body "Automated worker result for $TASK_ID" >> "$LOG_FILE" 2>&1 || true
  fi
fi

echo "Done. Log: $LOG_FILE"
