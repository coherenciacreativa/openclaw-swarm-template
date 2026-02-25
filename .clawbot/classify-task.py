#!/usr/bin/env python3
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / '.clawbot' / 'classifier-policy.json'
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
BACKLOG = ROOT / '.clawbot' / 'queue' / 'backlog.json'


def load(p, default):
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def tokenize(text):
    return re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]+", (text or '').lower())


def main():
    if len(sys.argv) < 2:
        print('Usage: classify-task.py <task-id>')
        sys.exit(1)

    task_id = sys.argv[1]
    policy = load(POLICY, {})
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])
    backlog = load(BACKLOG, {'items': []}).get('items', [])

    task = next((t for t in tasks if t.get('id') == task_id), None)
    b = next((i for i in backlog if i.get('id') == task_id), None)
    if not task and not b:
        print(json.dumps({'ok': False, 'error': f'task {task_id} not found'}))
        sys.exit(2)

    title = (task or b).get('title', '')
    note = (task or {}).get('note', '')
    source = (b or {}).get('source', '')
    text_tokens = tokenize(' '.join([title, note, source]))

    keywords = policy.get('keywords', {})
    scores = {}
    for ttype, kws in keywords.items():
        kws_l = [k.lower() for k in kws]
        hit = sum(1 for tok in text_tokens for kw in kws_l if kw in tok)
        # normalize to rough confidence in [0,1]
        conf = min(1.0, hit / max(1, len(kws_l)))
        scores[ttype] = conf

    best_type = max(scores, key=scores.get) if scores else policy.get('fallbackTaskType', 'default')
    best_conf = scores.get(best_type, 0.0)

    min_conf = float(policy.get('minConfidenceForAutoRoute', 0.65))
    fallback = policy.get('fallbackTaskType', 'default')

    auto_route = best_conf >= min_conf
    task_type = best_type if auto_route else fallback

    print(json.dumps({
        'ok': True,
        'taskId': task_id,
        'predictedType': best_type,
        'confidence': round(best_conf, 3),
        'threshold': min_conf,
        'autoRoute': auto_route,
        'taskType': task_type,
        'scores': scores
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
