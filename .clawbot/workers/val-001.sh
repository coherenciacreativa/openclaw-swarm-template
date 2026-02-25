#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
OUT="$ROOT/.clawbot/metrics/validation-worker-001.json"
TS="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
cat > "$OUT" <<JSON
{
  "id": "val-001",
  "timestamp": "$TS",
  "result": "ok",
  "check": "worker execution path"
}
JSON

git add "$OUT"
git commit -m "val-001: produce worker validation artifact"
