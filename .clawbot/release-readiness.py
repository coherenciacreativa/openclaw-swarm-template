#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
MERGE = ROOT / '.clawbot' / 'metrics' / 'merge-readiness.json'
QUALITY = ROOT / '.clawbot' / 'metrics' / 'task-quality.json'
COST = ROOT / '.clawbot' / 'metrics' / 'cost-ledger.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'release-readiness.md'


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def month_key():
    n = datetime.now(timezone.utc)
    return f"{n.year:04d}-{n.month:02d}"


def main():
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])
    merge = load(MERGE, {'readyCount': 0, 'items': []})
    quality = load(QUALITY, {'averageScore': 0.0})
    cost = load(COST, {'months': {}})

    total = len(tasks)
    done = len([t for t in tasks if t.get('status') == 'done'])
    running = len([t for t in tasks if t.get('status') == 'running'])
    blocked = len([t for t in tasks if t.get('status') == 'blocked'])
    readiness = 'READY' if blocked == 0 and running == 0 else 'NOT_READY'

    spent = float(cost.get('months', {}).get(month_key(), {}).get('spentUsd', 0.0))

    lines = [
        '# Release Readiness Summary',
        '',
        f'- Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}',
        f'- Readiness: **{readiness}**',
        f'- Tasks: total={total}, done={done}, running={running}, blocked={blocked}',
        f'- Merge-ready PRs: {merge.get("readyCount", 0)}',
        f'- Quality average: {quality.get("averageScore", 0.0)}',
        f'- Estimated spend this month (USD): {spent}',
        '',
        '## Action',
    ]

    if readiness == 'READY':
        lines.append('- ✅ Safe to proceed with release review / merge window.')
    else:
        lines.append('- ⚠️ Hold release. Resolve running/blocked tasks first.')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('\n'.join(lines) + '\n')

    print(json.dumps({'ok': True, 'readiness': readiness, 'path': str(OUT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
