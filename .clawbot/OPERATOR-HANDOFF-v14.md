# Operator Handoff Pack v14

This manual is for daily operation of the OpenClaw swarm stack.

## 1) Morning 15-minute playbook

### Minute 0-3 — Executive status
```bash
.clawbot/merge-readiness.py
.clawbot/daily-exec-digest.py
cat .clawbot/metrics/daily-digest.md
```
Goal: know if you are in READY / NOT_READY state.

### Minute 3-8 — Remove blockers first
```bash
.clawbot/approval-inbox.py
cat .clawbot/queue/approval-inbox.json
```
If approvals are pending:
```bash
.clawbot/approval-action.py approve <task-id> <task-type> Mantis
# or
.clawbot/approval-action.py reject <task-id> Mantis
```
Goal: unblock execution flow before adding new work.

### Minute 8-12 — Move execution
```bash
.clawbot/orchestrate-cycle.py --execute
.clawbot/check-tasks.sh
```
Goal: create measurable movement (commit/PR/state change).

### Minute 12-15 — Release check
```bash
.clawbot/release-readiness.py
cat .clawbot/metrics/release-readiness.md
```
Goal: confirm release posture and next action.

---

## 2) Scenario runbooks

### A) New task intake
1. Add task to backlog (`.clawbot/queue/backlog.json`) with `id`, `title`, `priority`, optional `taskType`, optional `workerCommand`.
2. Run:
```bash
.clawbot/update-triage.py
.clawbot/orchestrate-cycle.py --execute
```
3. Verify:
```bash
.clawbot/check-tasks.sh
```

### B) Blocked task recovery
1. Inspect blocked tasks:
```bash
.clawbot/check-tasks.sh
```
2. If blocked due to low-confidence route, approve override:
```bash
.clawbot/approval-action.py approve <task-id> <task-type> Mantis
```
3. Re-run cycle:
```bash
.clawbot/orchestrate-cycle.py --execute
```

### C) Approval-required event
1. View inbox:
```bash
cat .clawbot/queue/approval-inbox.json
```
2. Apply decision:
```bash
.clawbot/approval-action.py approve <task-id> <task-type> Mantis
# or
.clawbot/approval-action.py reject <task-id> Mantis
```
3. Confirm state delta:
```bash
.clawbot/check-tasks.sh
```

### D) Release-ready flow
1. Refresh gates and readiness:
```bash
.clawbot/merge-readiness.py
.clawbot/auto-close-merged.py
.clawbot/release-readiness.py
```
2. Read summary:
```bash
cat .clawbot/metrics/release-readiness.md
```

---

## 3) Golden commands (copy/paste)

```bash
# System bootstrap
.clawbot/bootstrap.sh

# Health checks
.clawbot/run-supervisor.sh
.clawbot/check-tasks.sh
.clawbot/reliability-watchdog.py

# Orchestration
.clawbot/update-triage.py
.clawbot/orchestrate-cycle.py
.clawbot/orchestrate-cycle.py --execute

# Governance / approvals
.clawbot/approval-inbox.py
.clawbot/approval-action.py approve <task-id> <task-type> Mantis
.clawbot/approval-action.py reject <task-id> Mantis

# Gates / release
.clawbot/merge-readiness.py
.clawbot/auto-close-merged.py
.clawbot/release-readiness.py

# Recovery
.clawbot/recovery-playbook.sh
```

---

## 4) Failure drills (practice)

### Drill 1 — low-confidence routing block
Expected: task moves to blocked with note requiring override.
Recovery: approve override and re-run cycle.

### Drill 2 — failing check path
Expected: watchdog writes incident snapshot and applies retry backoff.
Recovery: run recovery playbook and verify reliability state resets.

### Drill 3 — callback queue processing
Expected: queued callback is consumed and task status updates.
Recovery: inspect `approval-callback-results.jsonl` and re-run processor.

---

## 5) Daily operational DoD (Definition of Done)

By end of day, all should be true:
- [ ] No critical blocked tasks without owner+ETA
- [ ] Release readiness reviewed at least once
- [ ] Daily digest generated
- [ ] Reliability watchdog healthy (`failures=0`)
- [ ] Any approval-required items resolved or explicitly deferred

---

## 6) Weekly routine (anti-drift)

- Monday: validate policy files (`routing`, `cost`, `retry`, `merge`).
- Midweek: review quality and cost trends.
- Friday: prune stale backlog items and archive resolved lessons.

If in doubt: prioritize unblocking flow over adding new complexity.
