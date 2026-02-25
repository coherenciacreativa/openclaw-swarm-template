# .clawbot

## Robust execution primitives

### run-worker.sh
Spawns a task in an isolated git worktree (`.clawbot/worktrees/<task-id>`), runs a worker command, logs output, and attempts push/PR creation.

Usage:

```bash
.clawbot/run-worker.sh <task-id> <base-branch> <worker-command...>
```

Example:

```bash
.clawbot/run-worker.sh robust-001 main "echo 'hello' && git add . && git commit -m 'test'"
```

Logs:
- `.clawbot/logs/<task-id>.log`

---

### build-prompt.py
Compiles a worker prompt from active task metadata + business context + checklist and writes deterministic outputs.

Usage:

```bash
.clawbot/build-prompt.py <task-id>
```

Example:

```bash
.clawbot/build-prompt.py prod-001
```

Outputs (deterministic paths):
- Prompt markdown: `.clawbot/prompts/<task-id>.md`
- Metadata JSON: `.clawbot/prompts/<task-id>.meta.json`

The generated prompt includes:
- Explicit **Acceptance Criteria** section (sourced from `active-tasks.json` or `queue/backlog.json`)
- **Risk Checklist** section
- **Build Metadata** section with output paths and build signature

Quick inspect:

```bash
cat .clawbot/prompts/prod-001.md
cat .clawbot/prompts/prod-001.meta.json
```

---

### update-triage.py
Ranks backlog candidates and emits triage artifacts.

Usage:

```bash
.clawbot/update-triage.py
```

Outputs:
- `.clawbot/queue/triage-state.json`
- `.clawbot/queue/next-task.json`

---

### orchestrate-cycle.py
Runs one autonomous orchestration cycle:
1) triage
2) promote next task
3) optional worker execution
4) supervisor refresh
5) auto-close by PR/CI gates
6) quality scoring
7) checker refresh

Usage:

```bash
.clawbot/orchestrate-cycle.py          # promote/check only
.clawbot/orchestrate-cycle.py --execute # promote + run worker
```

---

### close-by-gates.py
Automatically closes/blocks tasks based on GitHub PR + CI gates.

Usage:

```bash
.clawbot/close-by-gates.py
```

---

### quality-score.py
Computes task quality scores and emits metrics:
- `.clawbot/metrics/task-quality.json`
- `.clawbot/metrics/task-quality.md`

Usage:

```bash
.clawbot/quality-score.py
```

---

### classify-task.py
Task-type classifier with confidence threshold and safe fallback to default route.

Usage:

```bash
.clawbot/classify-task.py <task-id>
```

Policy:
- `.clawbot/classifier-policy.json` (`minConfidenceForAutoRoute`, `fallbackTaskType`, keyword map)

If confidence is below threshold, orchestration can require a human override before execution.

---

### apply-override.py
Human-in-the-loop override for low-confidence routing decisions.

Usage:

```bash
.clawbot/apply-override.py <task-id> <task-type> [approver]
```

Stores approvals in:
- `.clawbot/routing-overrides.json`

---

### approval-inbox.py
Builds a queue of tasks waiting for human route approval.

Output:
- `.clawbot/queue/approval-inbox.json`

Usage:

```bash
.clawbot/approval-inbox.py
```

---

### approval-action.py
One-command approve/reject flow for tasks in approval inbox.

Usage:

```bash
.clawbot/approval-action.py approve <task-id> <task-type> [approver]
.clawbot/approval-action.py reject <task-id> [approver]
```

---

### notify-approvals.py
Builds deduplicated Telegram approval alerts with inline button payloads.

Outputs:
- `.clawbot/queue/approval-notify-payload.json`
- `.clawbot/queue/approval-notify-state.json`

Usage:

```bash
.clawbot/notify-approvals.py
```

Runtime automation:
- Cron job `Approval inbox notifier (telegram)` checks every 5 minutes and sends only new approval requests.

---

### handle-approval-callback.py
Parses callback data from inline buttons and applies approve/reject actions.

Usage:

```bash
.clawbot/handle-approval-callback.py "approve:<task-id>:<task-type>"
.clawbot/handle-approval-callback.py "reject:<task-id>"
```

---

### process-approval-callback-queue.py
Processes callback events from queue and writes results.

Input queue:
- `.clawbot/queue/approval-callbacks.jsonl`

State/result:
- `.clawbot/queue/approval-callbacks.state.json`
- `.clawbot/queue/approval-callback-results.jsonl`

Runtime automation:
- Cron job `Approval callback queue processor` checks every minute and applies new callbacks.

---

### select-worker.py
Adaptive routing: selects worker command + model hint by task type/policy.

Usage:

```bash
.clawbot/select-worker.py <task-id>
```

---

### cost-control.py
Cost guardrails for execution (reserve/check against monthly budget).

Usage:

```bash
.clawbot/cost-control.py check <taskType>
.clawbot/cost-control.py reserve <taskType>
```

---

### model-feedback.py
Builds routing recommendations from completed task outcomes (quality + retries) and auto-tunes `routing-policy.json` model hints when sample size is sufficient.

Outputs:
- `.clawbot/metrics/routing-feedback.json`
- updates `.clawbot/routing-policy.json` (modelHint + autoTunedAt)

Usage:

```bash
.clawbot/model-feedback.py
```

---

### merge-readiness.py
Evaluates PR merge readiness via policy gates (draft/CI/review decision).

Inputs:
- `.clawbot/merge-policy.json`

Output:
- `.clawbot/metrics/merge-readiness.json`

Usage:

```bash
.clawbot/merge-readiness.py
```

---

### auto-close-merged.py
Auto-closes tasks when linked PR is merged (and CI conditions are acceptable), or blocks on failing CI.

Output:
- `.clawbot/metrics/auto-close-report.json`

Usage:

```bash
.clawbot/auto-close-merged.py
```

---

### release-readiness.py
Produces one-click release readiness summary from tasks + merge + quality + cost metrics.

Output:
- `.clawbot/metrics/release-readiness.md`

Usage:

```bash
.clawbot/release-readiness.py
```

---

### daily-exec-digest.py
Builds a concise daily executive digest from swarm status, quality, cost, and merge readiness.

Output:
- `.clawbot/metrics/daily-digest.md`

Usage:

```bash
.clawbot/daily-exec-digest.py
```

---

### reliability-watchdog.py
Runs health checks over core orchestration components and applies retry backoff + incident snapshot + DLQ on repeated hard failures.

Config:
- `.clawbot/reliability-policy.json`

Outputs:
- `.clawbot/metrics/reliability-state.json`
- `.clawbot/metrics/incident-latest.md` (on failures)
- `.clawbot/queue/dlq.jsonl` (on max-retry hard failures)

Usage:

```bash
.clawbot/reliability-watchdog.py
```

---

### recovery-playbook.sh
One-command recovery pass over core loop components.

Usage:

```bash
.clawbot/recovery-playbook.sh
```

---

## Operator docs

- `OPERATOR-HANDOFF-v14.md` → full runbook by scenario
- `MORNING-15MIN-CARD.md` → quick daily operations card

---

## Multi-repo context routing (v16)

### context-router.py
Builds runtime merged context (global + repo + task) for selected task/repo.

Inputs:
- `.clawbot/context/global-context.json`
- `.clawbot/context/repos.json`
- `.clawbot/active-tasks.json`

Output:
- `.clawbot/context/runtime-context.json`

Usage:

```bash
.clawbot/context-router.py --task-id <task-id> --print-json
.clawbot/context-router.py --repo <repo-key> --print-json
```

### init-swarm.sh
Installs `.clawbot` baseline into another git repo.

Usage:

```bash
.clawbot/init-swarm.sh /path/to/other/repo
```

### portfolio-dashboard.py
Builds a cross-repo status dashboard from each repo checker output.

Outputs:
- `.clawbot/metrics/portfolio-dashboard.json`
- `.clawbot/metrics/portfolio-dashboard.md`

Usage:

```bash
.clawbot/portfolio-dashboard.py
```

---

### pr-portfolio-watch.py
Cross-repo PR watcher (open PRs, CI/review status, merge-ready count).

Outputs:
- `.clawbot/metrics/pr-portfolio-watch.json`
- `.clawbot/metrics/pr-portfolio-watch.md`

Usage:

```bash
.clawbot/pr-portfolio-watch.py
```

---

### pr-stale-nudger.py
Auto-comments stale open PRs with next required action (CI/review/draft), with cooldown and dedupe.

Config:
- `.clawbot/pr-nudge-policy.json`

State/report:
- `.clawbot/metrics/pr-nudge-state.json`
- `.clawbot/metrics/pr-nudge-report.json`

Usage:

```bash
.clawbot/pr-stale-nudger.py
```

---

### workers/
Task-specific worker scripts called by `run-worker.sh`.

Example:
- `.clawbot/workers/prod-003.sh` generates `cycle-heartbeat.json` and commits it.
