#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
QUALITY = ROOT / '.clawbot' / 'metrics' / 'task-quality.json'
COST = ROOT / '.clawbot' / 'metrics' / 'cost-ledger.json'
MERGE = ROOT / '.clawbot' / 'metrics' / 'merge-readiness.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'daily-digest.md'


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def month_key():
    now = datetime.now(timezone.utc)
    return f"{now.year:04d}-{now.month:02d}"


def main():
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])
    quality = load(QUALITY, {'averageScore': 0.0})
    cost = load(COST, {'months': {}})
    merge = load(MERGE, {'readyCount': 0, 'items': []})

    total = len(tasks)
    done = len([t for t in tasks if t.get('status') == 'done'])
    running = len([t for t in tasks if t.get('status') == 'running'])
    blocked = len([t for t in tasks if t.get('status') == 'blocked'])

    mk = month_key()
    spent = float(cost.get('months', {}).get(mk, {}).get('spentUsd', 0.0))

    lines = [
        '# Daily Executive Digest',
        '',
        f'- Generated (UTC): {datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}',
        f'- Swarm status: total={total}, done={done}, running={running}, blocked={blocked}',
        f'- Quality average score: {quality.get("averageScore", 0.0)}',
        f'- Estimated spend this month (USD): {spent}',
        f'- Merge-ready PRs: {merge.get("readyCount", 0)}',
        '',
        '## Merge readiness snapshot',
    ]

    for item in merge.get('items', [])[:10]:
        lines.append(
            f"- PR #{item.get('pr')}: ready={item.get('readyToMerge')} · ci={item.get('ci')} · review={item.get('reviewDecision')} · {item.get('url')}"
        )

    if not merge.get('items'):
        lines.append('- No tracked PRs yet.')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'ok': True, 'path': str(OUT), 'readyCount': merge.get('readyCount', 0)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
