#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OVR = ROOT / '.clawbot' / 'routing-overrides.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load():
    if not OVR.exists():
        return {'overrides': {}}
    return json.loads(OVR.read_text())


def save(d):
    OVR.write_text(json.dumps(d, indent=2, ensure_ascii=False) + '\n')


def main():
    if len(sys.argv) < 3:
        print('Usage: apply-override.py <task-id> <task-type> [approver]')
        sys.exit(1)

    task_id = sys.argv[1]
    task_type = sys.argv[2]
    approver = sys.argv[3] if len(sys.argv) > 3 else 'human'

    d = load()
    d.setdefault('overrides', {})[task_id] = {
        'taskType': task_type,
        'approvedBy': approver,
        'approvedAt': now_iso()
    }
    save(d)
    print(json.dumps({'ok': True, 'taskId': task_id, 'taskType': task_type, 'approvedBy': approver}, ensure_ascii=False))


if __name__ == '__main__':
    main()
