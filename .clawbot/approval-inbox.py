#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
OUT = ROOT / '.clawbot' / 'queue' / 'approval-inbox.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def main():
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])

    waiting = []
    for t in tasks:
        note = (t.get('note') or '').lower()
        cls = t.get('classification') or {}
        needs_override = (
            'requires human override' in note
            or (cls and not cls.get('autoRoute', True))
        )
        if t.get('status') in {'blocked', 'running'} and needs_override:
            waiting.append({
                'taskId': t.get('id'),
                'title': t.get('title'),
                'status': t.get('status'),
                'predictedType': cls.get('predictedType'),
                'confidence': cls.get('confidence'),
                'threshold': cls.get('threshold'),
                'owner': t.get('owner', 'UNASSIGNED'),
                'eta': t.get('eta', 'NO_ETA'),
                'note': t.get('note', ''),
                'suggestedCommand': f".clawbot/apply-override.py {t.get('id')} <task-type> Mantis"
            })

    payload = {
        'updatedAt': now_iso(),
        'count': len(waiting),
        'items': waiting
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'ok': True, 'count': len(waiting), 'path': str(OUT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
