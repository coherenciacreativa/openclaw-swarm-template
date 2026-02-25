#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
POLICY = ROOT / '.clawbot' / 'merge-policy.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'merge-readiness.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def gh_json(args):
    p = subprocess.run(['gh', *args], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout)
    except Exception:
        return None


def ci_state(rollup):
    if not isinstance(rollup, list) or not rollup:
        return 'unknown'
    pending = False
    failing = False
    success = False
    for r in rollup:
        st = str(r.get('status') or '').upper()
        conc = str(r.get('conclusion') or '').upper()
        if st in {'IN_PROGRESS', 'QUEUED', 'PENDING', 'WAITING'}:
            pending = True
        if conc in {'FAILURE', 'TIMED_OUT', 'CANCELLED', 'ACTION_REQUIRED', 'STARTUP_FAILURE'}:
            failing = True
        if conc in {'SUCCESS', 'NEUTRAL', 'SKIPPED'}:
            success = True
    if failing:
        return 'failing'
    if pending:
        return 'pending'
    if success:
        return 'passing'
    return 'unknown'


def main():
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])
    policy = load(POLICY, {
        'requireCiPassing': True,
        'requireNonDraftPr': True,
        'requireApprovedReviewCount': 1,
        'allowAutoMerge': False,
        'notifyOnly': True,
    })

    items = []
    for t in tasks:
        pr = t.get('pr')
        if not isinstance(pr, int):
            continue

        prv = gh_json(['pr', 'view', str(pr), '--json', 'number,title,url,state,isDraft,reviewDecision,statusCheckRollup'])
        if not prv:
            continue

        ci = ci_state(prv.get('statusCheckRollup'))
        review_decision = str(prv.get('reviewDecision') or '').upper()

        checks = {
            'nonDraft': (not prv.get('isDraft', False)) if policy.get('requireNonDraftPr', True) else True,
            'ciPassing': (ci == 'passing') if policy.get('requireCiPassing', True) else True,
            'reviewApproved': (review_decision == 'APPROVED') if int(policy.get('requireApprovedReviewCount', 1)) > 0 else True,
        }
        ready = all(checks.values()) and str(prv.get('state') or '').upper() == 'OPEN'

        items.append({
            'taskId': t.get('id'),
            'pr': pr,
            'url': prv.get('url'),
            'title': prv.get('title'),
            'state': prv.get('state'),
            'ci': ci,
            'reviewDecision': review_decision,
            'checks': checks,
            'readyToMerge': ready,
        })

    out = {
        'updatedAt': now_iso(),
        'policy': policy,
        'items': items,
        'readyCount': len([i for i in items if i.get('readyToMerge')]),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'ok': True, 'readyCount': out['readyCount'], 'tracked': len(items)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
