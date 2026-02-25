#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "[bootstrap] root: $ROOT"

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "[bootstrap] missing required command: $1" >&2
    exit 1
  fi
}

need_cmd python3
need_cmd git
need_cmd jq

if ! command -v gh >/dev/null 2>&1; then
  echo "[bootstrap] warning: gh not found (PR/CI enrich features limited)"
fi

mkdir -p "$ROOT/.clawbot/queue" "$ROOT/.clawbot/metrics" "$ROOT/.clawbot/workers" "$ROOT/.clawbot/logs" "$ROOT/.clawbot/context" "$ROOT/.clawbot/prompts"

# Ensure key state files exist
[[ -f "$ROOT/.clawbot/active-tasks.json" ]] || cat > "$ROOT/.clawbot/active-tasks.json" <<'JSON'
{
  "tasks": []
}
JSON

[[ -f "$ROOT/.clawbot/queue/backlog.json" ]] || cat > "$ROOT/.clawbot/queue/backlog.json" <<'JSON'
{
  "items": []
}
JSON

[[ -f "$ROOT/.clawbot/queue/approval-callbacks.state.json" ]] || cat > "$ROOT/.clawbot/queue/approval-callbacks.state.json" <<'JSON'
{
  "offset": 0
}
JSON

[[ -f "$ROOT/.clawbot/queue/approval-notify-state.json" ]] || cat > "$ROOT/.clawbot/queue/approval-notify-state.json" <<'JSON'
{
  "sentTaskIds": []
}
JSON

[[ -f "$ROOT/.clawbot/routing-overrides.json" ]] || cat > "$ROOT/.clawbot/routing-overrides.json" <<'JSON'
{
  "overrides": {}
}
JSON

[[ -f "$ROOT/.clawbot/queue/dlq.jsonl" ]] || : > "$ROOT/.clawbot/queue/dlq.jsonl"
[[ -f "$ROOT/.clawbot/queue/approval-callbacks.jsonl" ]] || : > "$ROOT/.clawbot/queue/approval-callbacks.jsonl"

# Make scripts executable
find "$ROOT/.clawbot" -maxdepth 2 -type f \( -name "*.py" -o -name "*.sh" \) -print0 | xargs -0 chmod +x

echo "[bootstrap] running initial health chain"
python3 "$ROOT/.clawbot/update-triage.py" >/dev/null || true
bash "$ROOT/.clawbot/run-supervisor.sh" >/dev/null || true
bash "$ROOT/.clawbot/check-tasks.sh" >/dev/null || true
python3 "$ROOT/.clawbot/merge-readiness.py" >/dev/null || true
python3 "$ROOT/.clawbot/quality-score.py" >/dev/null || true
python3 "$ROOT/.clawbot/model-feedback.py" >/dev/null || true
python3 "$ROOT/.clawbot/approval-inbox.py" >/dev/null || true
python3 "$ROOT/.clawbot/reliability-watchdog.py" >/dev/null || true

cat <<'TXT'
[bootstrap] done ✅
Next:
  1) .clawbot/orchestrate-cycle.py
  2) .clawbot/orchestrate-cycle.py --execute
  3) cat .clawbot/metrics/release-readiness.md
TXT
