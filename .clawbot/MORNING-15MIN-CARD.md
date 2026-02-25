# Morning 15-Minute Card (Quick Ops)

1) Executive snapshot
```bash
.clawbot/daily-exec-digest.py && cat .clawbot/metrics/daily-digest.md
```

2) Clear approvals/blockers
```bash
.clawbot/approval-inbox.py && cat .clawbot/queue/approval-inbox.json
```
(approve/reject if needed)

3) Push one cycle
```bash
.clawbot/orchestrate-cycle.py --execute
.clawbot/check-tasks.sh
```

4) Release posture
```bash
.clawbot/release-readiness.py && cat .clawbot/metrics/release-readiness.md
```

Target outcome: visible movement + no silent blockers.
