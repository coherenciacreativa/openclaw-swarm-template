#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
ROUTING = ROOT / '.clawbot' / 'routing-policy.json'
QUALITY = ROOT / '.clawbot' / 'metrics' / 'task-quality.json'
COST_LEDGER = ROOT / '.clawbot' / 'metrics' / 'cost-ledger.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'routing-feedback.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def detect_type(task_id: str, title: str):
    t = (title or '').lower()
    if 'triage' in t or 'queue' in t:
        return 'triage'
    if 'prompt' in t or 'compiler' in t or 'backend' in t:
        return 'backend'
    if 'summary' in t or 'docs' in t:
        return 'docs'
    if 'ops' in t or 'heartbeat' in t:
        return 'ops'
    if task_id.startswith('prod-'):
        return 'backend'
    return 'default'


def recommend_model(avg_score, avg_retries):
    if avg_score >= 90 and avg_retries <= 0.5:
        return 'codex-fast'
    if avg_score >= 75:
        return 'codex'
    return 'codex-strong'


def main():
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])
    routing = load(ROUTING, {'default': {}, 'routes': {}})
    quality = load(QUALITY, {'tasks': []}).get('tasks', [])
    qmap = {q.get('id'): q for q in quality if q.get('id')}

    # Build simple per-type telemetry from completed tasks
    by_type = {}
    for t in tasks:
        if t.get('status') != 'done':
            continue
        task_id = t.get('id', '')
        task_type = detect_type(task_id, t.get('title', ''))
        retries = int(t.get('retries', 0) or 0)
        score = (qmap.get(task_id) or {}).get('score', 80)

        bucket = by_type.setdefault(task_type, {
            'count': 0,
            'scores': [],
            'retries': []
        })
        bucket['count'] += 1
        bucket['scores'].append(score)
        bucket['retries'].append(retries)

    recommendations = {}
    for ttype, b in by_type.items():
        avg_score = round(sum(b['scores']) / len(b['scores']), 1) if b['scores'] else 0
        avg_retries = round(sum(b['retries']) / len(b['retries']), 2) if b['retries'] else 0
        rec_model = recommend_model(avg_score, avg_retries)
        recommendations[ttype] = {
            'avgScore': avg_score,
            'avgRetries': avg_retries,
            'recommendedModelHint': rec_model,
            'sampleSize': b['count']
        }

        # Auto-tune routing policy modelHint only when enough evidence
        if b['count'] >= 2:
            routing.setdefault('routes', {}).setdefault(ttype, {})['modelHint'] = rec_model
            routing['routes'][ttype]['autoTunedAt'] = now_iso()

    ROUTING.write_text(json.dumps(routing, indent=2, ensure_ascii=False) + '\n')

    out = {
        'updatedAt': now_iso(),
        'recommendations': recommendations,
        'autoTunedRouteTypes': [k for k, v in recommendations.items() if v.get('sampleSize', 0) >= 2]
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n')

    print(json.dumps({'ok': True, 'updatedAt': out['updatedAt'], 'types': list(recommendations.keys())}, ensure_ascii=False))


if __name__ == '__main__':
    main()
