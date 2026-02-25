#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = ROOT / '.clawbot' / 'approval-action.py'


def run(args):
    p = subprocess.run(['python3', str(ACTION), *args], capture_output=True, text=True)
    return p.returncode, (p.stdout or '').strip(), (p.stderr or '').strip()


def main():
    if len(sys.argv) < 2:
        print('Usage: handle-approval-callback.py <callback-data>')
        sys.exit(1)

    data = sys.argv[1].strip()
    # Formats:
    # approve:<task-id>:<task-type>
    # reject:<task-id>
    parts = data.split(':')
    if len(parts) < 2:
        print(json.dumps({'ok': False, 'error': 'invalid callback format'}))
        sys.exit(2)

    action = parts[0].lower()
    task_id = parts[1]

    if action == 'approve':
        task_type = parts[2] if len(parts) >= 3 else 'default'
        rc, out, err = run(['approve', task_id, task_type, 'TelegramUser'])
        ok = rc == 0
        print(json.dumps({'ok': ok, 'action': 'approve', 'taskId': task_id, 'taskType': task_type, 'stdout': out, 'stderr': err}, ensure_ascii=False))
        sys.exit(0 if ok else 3)

    if action == 'reject':
        rc, out, err = run(['reject', task_id, 'TelegramUser'])
        ok = rc == 0
        print(json.dumps({'ok': ok, 'action': 'reject', 'taskId': task_id, 'stdout': out, 'stderr': err}, ensure_ascii=False))
        sys.exit(0 if ok else 4)

    print(json.dumps({'ok': False, 'error': 'unsupported action'}))
    sys.exit(5)


if __name__ == '__main__':
    main()
