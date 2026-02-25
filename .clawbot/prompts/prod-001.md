# Worker Prompt (prod-001)

Generated: 2026-02-25T10:30:40Z

## Objective
Context-aware prompt compiler

## Task Metadata
- ID: prod-001
- Branch: feat/prod-context-prompt-compiler
- Status: running
- Note: Unblocked by owner assignment; delivering micro-commit for prompt compiler JSON output mode.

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

## Acceptance Criteria
Source: `queue/backlog.json`
- Build prompt from task + business context + constraints
- Emit deterministic markdown prompt file
- Include done checklist and risk notes

## Risk Checklist
- [ ] Scope creep risk controlled (task: prod-001)
- [ ] Security constraints reviewed (Never expose credentials, Least-privilege for automations)
- [ ] Delivery constraints reviewed (Small verifiable commits, Escalate stalls quickly)
- [ ] PR requirement considered (True)
- [ ] CI requirement considered (True)
- [ ] Rollback or mitigation approach identified for high-impact changes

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


## Build Metadata
- Output Path: `.clawbot/prompts/prod-001.md`
- Metadata Path: `.clawbot/prompts/prod-001.meta.json`
- Build Signature: `50dc6b14977bebc0e0ba439dc1a039fc968d4b72b917ccec843e495456a4f5f3`

## Execution Rules
1. Produce a small verifiable commit.
2. If blocked, write explicit blocker + owner + ETA in task note.
3. Keep changes scoped to task objective.
