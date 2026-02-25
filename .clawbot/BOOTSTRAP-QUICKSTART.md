# OpenClaw Swarm v1.0 — Bootstrap Quickstart

This is the minimal command set to replicate the baseline stack in another repo.

## 0) Clone baseline

```bash
git clone https://github.com/coherenciacreativa/openclaw-swarm-starter.git
cd openclaw-swarm-starter
```

## 1) One-command bootstrap (recommended)

```bash
.clawbot/bootstrap.sh
```

This will:
- verify prerequisites,
- create required directories/state files,
- set executable permissions,
- run an initial health chain.

## 2) Verify prerequisites manually (optional)

```bash
command -v python3
command -v git
command -v gh
command -v jq
```

## 2) Initial health pass

```bash
.clawbot/update-triage.py
.clawbot/run-supervisor.sh
.clawbot/check-tasks.sh
```

## 3) Run one orchestration cycle

```bash
.clawbot/orchestrate-cycle.py
```

## 4) Run execution cycle (when backlog has ready tasks)

```bash
.clawbot/orchestrate-cycle.py --execute
```

## 5) Gate + readiness checks

```bash
.clawbot/merge-readiness.py
.clawbot/auto-close-merged.py
.clawbot/release-readiness.py
cat .clawbot/metrics/release-readiness.md
```

## 6) Approval flow (if low-confidence route blocks task)

```bash
.clawbot/approval-inbox.py
cat .clawbot/queue/approval-inbox.json

# Approve one task route
.clawbot/approval-action.py approve <task-id> <task-type> Mantis
```

## 7) Reliability controls

```bash
.clawbot/reliability-watchdog.py
.clawbot/recovery-playbook.sh
```

## 8) Telegram automation jobs (already included in this environment)
- Approval inbox notifier
- Approval callback queue processor
- Reliability watchdog loop
- Daily executive digest

---

## Baseline v1.0 scope included
- Deterministic checker + natural summary
- Supervisor with retries/escalation
- Isolated worker runner (worktrees)
- Context-aware prompt compiler
- Triage queue + next candidate
- Adaptive routing + cost guardrails
- Classifier with confidence + human override
- Approval inbox + callback processor
- Merge-readiness + auto-close + release-readiness
- Daily executive digest
