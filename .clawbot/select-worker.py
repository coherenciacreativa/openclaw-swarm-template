#!/usr/bin/env python3
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / '.clawbot' / 'routing-policy.json'
BACKLOG = ROOT / '.clawbot' / 'queue' / 'backlog.json'
TASKS = ROOT / '.clawbot' / 'active-tasks.json'


def load(p):
    return json.loads(p.read_text()) if p.exists() else {}


def detect_task_type(task, backlog_item):
    for src in (task, backlog_item or {}):
        t = src.get('taskType') or src.get('type')
        if t:
            return str(t).lower()
    title = (task.get('title') or '').lower()
    if 'triage' in title or 'queue' in title:
        return 'triage'
    if 'prompt' in title or 'compiler' in title:
        return 'backend'
    if 'summary' in title or 'document' in title:
        return 'docs'
    if 'ops' in title or 'heartbeat' in title:
        return 'ops'
    return 'default'


def main():
    if len(sys.argv) < 2:
        print('Usage: select-worker.py <task-id>')
        sys.exit(1)

    task_id = sys.argv[1]
    tasks = load(TASKS).get('tasks', [])
    backlog = load(BACKLOG).get('items', [])
    policy = load(POLICY)

    task = next((t for t in tasks if t.get('id') == task_id), None)
    if not task:
        print(json.dumps({'ok': False, 'error': f'task {task_id} not found'}))
        sys.exit(2)

    backlog_item = next((b for b in backlog if b.get('id') == task_id), None)
    task_type = detect_task_type(task, backlog_item)

    route = policy.get('routes', {}).get(task_type) or policy.get('default', {})
    cmd = route.get('workerCommand', '').replace('{taskId}', task_id)

    out = {
        'ok': True,
        'taskId': task_id,
        'taskType': task_type,
        'workerCommand': cmd,
        'modelHint': route.get('modelHint', 'codex'),
        'reason': route.get('reason', 'policy-route')
    }
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main()
