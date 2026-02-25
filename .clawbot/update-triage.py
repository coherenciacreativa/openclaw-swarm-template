#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKLOG = ROOT / '.clawbot' / 'queue' / 'backlog.json'
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
OUT = ROOT / '.clawbot' / 'queue' / 'triage-state.json'
NEXT_TASK_OUT = ROOT / '.clawbot' / 'queue' / 'next-task.json'

PRIORITY_ORDER = {
    'critical': 0,
    'high': 1,
    'medium': 2,
    'low': 3,
    'backlog': 4,
}


def load(p):
    return json.loads(p.read_text()) if p.exists() else {}


def utc_now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def priority_rank(item):
    priority = str(item.get('priority', 'medium')).strip().lower()
    return PRIORITY_ORDER.get(priority, PRIORITY_ORDER['medium'])


def blocked_record(task):
    owner = task.get('owner') or 'UNASSIGNED'
    eta = task.get('eta') or 'NO_ETA'
    severity = task.get('severity') or 'medium'
    return {
        'id': task.get('id'),
        'owner': owner,
        'eta': eta,
        'severity': severity,
        'note': task.get('note', ''),
    }


def next_task_payload(item):
    if not item:
        return {
            'updatedAt': utc_now(),
            'hasActionableTask': False,
            'nextTask': None,
        }

    return {
        'updatedAt': utc_now(),
        'hasActionableTask': True,
        'nextTask': item,
    }


def main():
    backlog = load(BACKLOG).get('items', [])
    tasks = load(TASKS).get('tasks', [])

    known_task_ids = {t.get('id') for t in tasks}
    ready = [b for b in backlog if b.get('status') == 'ready' and b.get('id') not in known_task_ids]
    ranked_ready = sorted(ready, key=lambda b: (priority_rank(b), b.get('id', '')))

    blocked = [blocked_record(t) for t in tasks if t.get('status') == 'blocked']

    blocked_severity = {}
    for b in blocked:
        sev = b.get('severity', 'medium')
        blocked_severity[sev] = blocked_severity.get(sev, 0) + 1

    out = {
        'updatedAt': utc_now(),
        'activeCount': len([t for t in tasks if t.get('status') not in ('done', 'cancelled')]),
        'readyBacklogCount': len(ranked_ready),
        'nextCandidates': ranked_ready[:3],
        'blocked': blocked,
        'blockedCountBySeverity': blocked_severity,
    }

    next_task = next_task_payload(ranked_ready[0] if ranked_ready else None)

    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
    NEXT_TASK_OUT.write_text(json.dumps(next_task, indent=2, ensure_ascii=False) + '\n')

    print(
        json.dumps(
            {
                'triageState': out,
                'nextTask': next_task,
            },
            ensure_ascii=False,
        )
    )


if __name__ == '__main__':
    main()
