#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "[playbook] running supervisor/checker/triage/orchestrator health pass"
python3 "$ROOT/.clawbot/update-triage.py" >/dev/null || true
bash "$ROOT/.clawbot/run-supervisor.sh" >/dev/null || true
python3 "$ROOT/.clawbot/merge-readiness.py" >/dev/null || true
python3 "$ROOT/.clawbot/quality-score.py" >/dev/null || true
python3 "$ROOT/.clawbot/model-feedback.py" >/dev/null || true
python3 "$ROOT/.clawbot/approval-inbox.py" >/dev/null || true
python3 "$ROOT/.clawbot/orchestrate-cycle.py" >/dev/null || true
bash "$ROOT/.clawbot/check-tasks.sh" >/dev/null || true

echo "[playbook] done"
