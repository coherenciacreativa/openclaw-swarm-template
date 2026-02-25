#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TASKS_FILE="$ROOT/.clawbot/active-tasks.json"

if ! command -v jq >/dev/null 2>&1; then
  echo "ERROR: jq is required (brew install jq)" >&2
  exit 1
fi

if [[ ! -f "$TASKS_FILE" ]]; then
  echo "{\"ok\":false,\"error\":\"missing active-tasks.json\"}"
  exit 1
fi

now_iso="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

summary=$(jq -r --arg now "$now_iso" '
  .tasks as $tasks |
  {
    ok: true,
    generatedAt: $now,
    total: ($tasks | length),
    running: ($tasks | map(select(.status=="running")) | length),
    blocked: ($tasks | map(select(.status=="blocked")) | length),
    done: ($tasks | map(select(.status=="done")) | length),
    needsAttention: ($tasks | map(select((.status=="blocked") or ((.retries // 0) >= (.maxRetries // 3))))),
    tasks: ($tasks | map({
      id,
      title,
      status,
      branch,
      pr: (.pr // null),
      ci: (.ci // "unknown"),
      retries: (.retries // 0),
      maxRetries: (.maxRetries // 3),
      updatedAt: (.updatedAt // null),
      note: (.note // "")
    }))
  }
' "$TASKS_FILE")

# Optional enrichment with GitHub PR/CI (if gh is installed)
if command -v gh >/dev/null 2>&1; then
  summary="$(SUMMARY_JSON="$summary" python3 - <<'PY'
import json, os, subprocess

summary = json.loads(os.environ.get("SUMMARY_JSON", "{}"))

def run_gh(args):
    p = subprocess.run(["gh", *args], capture_output=True, text=True)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout), None
    except Exception:
        return None, "invalid_json"

def ci_from_rollup(rollup):
    if not isinstance(rollup, list) or not rollup:
        return "unknown"

    pending = False
    failing = False
    seen_terminal = False

    for item in rollup:
        status = (item.get("status") or "").upper()
        conclusion = (item.get("conclusion") or "").upper()

        if status in {"IN_PROGRESS", "QUEUED", "PENDING", "WAITING", "REQUESTED"}:
            pending = True
        if conclusion in {"FAILURE", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"}:
            failing = True
        if conclusion in {"SUCCESS", "NEUTRAL", "SKIPPED"}:
            seen_terminal = True

    if failing:
        return "failing"
    if pending:
        return "pending"
    if seen_terminal:
        return "passing"
    return "unknown"

for task in summary.get("tasks", []):
    task["ghChecked"] = False
    task["ghError"] = None

    pr_data = None

    # Prefer explicit PR number in task metadata
    if isinstance(task.get("pr"), int):
        pr_data, err = run_gh([
            "pr", "view", str(task["pr"]),
            "--json", "number,url,state,mergeStateStatus,statusCheckRollup,headRefName"
        ])
        if err:
            task["ghError"] = err
    else:
        # Try discovering PR by branch name
        branch = task.get("branch")
        if branch:
            lst, err = run_gh([
                "pr", "list", "--head", branch, "--state", "all", "--limit", "1",
                "--json", "number,url,state,mergeStateStatus,statusCheckRollup,headRefName"
            ])
            if err:
                task["ghError"] = err
            elif isinstance(lst, list) and lst:
                pr_data = lst[0]

    if pr_data:
        task["ghChecked"] = True
        task["pr"] = pr_data.get("number")
        task["prUrl"] = pr_data.get("url")
        task["prState"] = pr_data.get("state")
        task["mergeState"] = pr_data.get("mergeStateStatus")
        task["ci"] = ci_from_rollup(pr_data.get("statusCheckRollup"))

# Recompute top-level counters based on potentially enriched task states
summary["running"] = sum(1 for t in summary.get("tasks", []) if t.get("status") == "running")
summary["blocked"] = sum(1 for t in summary.get("tasks", []) if t.get("status") == "blocked")
summary["done"] = sum(1 for t in summary.get("tasks", []) if t.get("status") == "done")

print(json.dumps(summary, ensure_ascii=False))
PY
)"
fi

echo "$summary" | jq .
