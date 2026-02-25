#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
OUT_JSON = ROOT / '.clawbot' / 'metrics' / 'task-quality.json'
OUT_MD = ROOT / '.clawbot' / 'metrics' / 'task-quality.md'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def score_task(t):
    score = 100
    retries = int(t.get('retries', 0))
    score -= retries * 10
    if t.get('status') == 'blocked':
        score -= 30
    if t.get('status') == 'running':
        score -= 5
    if t.get('ci') == 'failing':
        score -= 25
    if (t.get('owner') in (None, '', 'UNASSIGNED')) and t.get('status') == 'blocked':
        score -= 15
    return max(0, min(100, score))


def band(score):
    if score >= 85:
        return 'A'
    if score >= 70:
        return 'B'
    if score >= 55:
        return 'C'
    return 'D'


def main():
    data = json.loads(TASKS.read_text()) if TASKS.exists() else {'tasks': []}
    tasks = data.get('tasks', [])

    rows = []
    for t in tasks:
        s = score_task(t)
        rows.append({
            'id': t.get('id'),
            'status': t.get('status'),
            'score': s,
            'band': band(s),
            'retries': t.get('retries', 0),
            'ci': t.get('ci', 'unknown')
        })

    avg = round(sum(r['score'] for r in rows) / len(rows), 1) if rows else 0.0
    payload = {
        'updatedAt': now_iso(),
        'averageScore': avg,
        'tasks': rows
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')

    lines = [
        '# Task Quality Score',
        '',
        f'- Updated: {payload["updatedAt"]}',
        f'- Average score: {avg}',
        '',
        '## Tasks',
    ]
    for r in rows:
        lines.append(f"- {r['id']}: score={r['score']} ({r['band']}) · status={r['status']} · retries={r['retries']} · ci={r['ci']}")

    OUT_MD.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'ok': True, 'averageScore': avg, 'count': len(rows)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
