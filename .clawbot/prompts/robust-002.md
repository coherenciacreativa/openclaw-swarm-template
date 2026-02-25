# Worker Prompt (robust-002)

Generated: 2026-02-25T03:56:30Z

## Objective
Retry policy + escalation gates

## Task Metadata
- Branch: feat/robust-retry-policy
- Status: done
- Note: Done: added configurable retry-policy.json + escalation gates in execution-supervisor with escalation log output.

## Business Context
- Product: openclaw-swarm-starter
- Stage: early
- Goals: Reliable autonomous agent orchestration, Fast shipping with quality gates, Operator trust via clear status and escalation

## Constraints
- Security: Never expose credentials, Least-privilege for automations
- Delivery: Small verifiable commits, Escalate stalls quickly

## Quality Gates
- Requires PR: True
- Requires CI: True
- Requires Done Checklist: True

## Done Checklist
# Done Checklist (Agent Swarm)

A task is DONE only when all checks are true:

- [ ] PR created and linked
- [ ] Branch rebased/synced with target base
- [ ] CI green (lint, types, tests)
- [ ] Reviewer checks passed (configured reviewers)
- [ ] UI screenshot attached if UI changed
- [ ] Acceptance criteria from task spec validated
- [ ] Rollback note included (if risky change)


## Execution Rules
1. Produce a small verifiable commit.
2. If blocked, write explicit blocker + owner + ETA in task note.
3. Keep changes scoped to task objective.
