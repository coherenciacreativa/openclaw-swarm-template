#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
APPLY = ROOT / '.clawbot' / 'apply-override.py'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def main():
    if len(sys.argv) < 3:
        print('Usage: approval-action.py <approve|reject> <task-id> [task-type] [approver]')
        sys.exit(1)

    action = sys.argv[1].lower()
    task_id = sys.argv[2]
    task_type = sys.argv[3] if len(sys.argv) > 3 else None
    approver = sys.argv[4] if len(sys.argv) > 4 else 'Mantis'

    data = load(TASKS, {'tasks': []})
    task = next((t for t in data.get('tasks', []) if t.get('id') == task_id), None)
    if not task:
        print(json.dumps({'ok': False, 'error': f'task {task_id} not found'}))
        sys.exit(2)

    if action == 'approve':
        if not task_type:
            print(json.dumps({'ok': False, 'error': 'task-type required for approve'}))
            sys.exit(3)

        subprocess.check_call(['python3', str(APPLY), task_id, task_type, approver])
        task['status'] = 'running'
        task['updatedAt'] = now_iso()
        task['note'] = f'Override approved by {approver}; route forced to {task_type}.'
        task['owner'] = approver
        task.setdefault('eta', 'NO_ETA')

    elif action == 'reject':
        task['status'] = 'blocked'
        task['updatedAt'] = now_iso()
        task['note'] = f'Override rejected by {approver}; task requires re-scope.'
        task['owner'] = approver
        task.setdefault('eta', 'NO_ETA')
        task['severity'] = 'medium'
    else:
        print(json.dumps({'ok': False, 'error': 'action must be approve or reject'}))
        sys.exit(4)

    save(TASKS, data)
    print(json.dumps({'ok': True, 'action': action, 'taskId': task_id, 'status': task.get('status')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
