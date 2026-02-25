#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'auto-close-report.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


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
    data = load(TASKS, {'tasks': []})
    changed = []

    for t in data.get('tasks', []):
        if t.get('status') == 'done':
            continue
        pr = t.get('pr')
        if not isinstance(pr, int):
            continue

        prv = gh_json(['pr', 'view', str(pr), '--json', 'number,state,mergedAt,statusCheckRollup,url'])
        if not prv:
            continue

        ci = ci_state(prv.get('statusCheckRollup'))
        merged = bool(prv.get('mergedAt'))
        state = str(prv.get('state') or '').upper()

        t['prUrl'] = prv.get('url')
        t['ci'] = ci

        if merged and ci in {'passing', 'unknown'}:
            t['status'] = 'done'
            t['updatedAt'] = now_iso()
            t['note'] = f"Auto-closed by merged PR gate: PR #{pr}, ci={ci}."
            changed.append({'taskId': t.get('id'), 'pr': pr, 'action': 'closed-merged'})
        elif state == 'OPEN' and ci == 'failing':
            t['status'] = 'blocked'
            t['severity'] = 'high'
            t['updatedAt'] = now_iso()
            t['note'] = f"Blocked by failing CI for PR #{pr}."
            changed.append({'taskId': t.get('id'), 'pr': pr, 'action': 'blocked-failing-ci'})

    save(TASKS, data)
    report = {'updatedAt': now_iso(), 'changed': changed, 'changedCount': len(changed)}
    save(OUT, report)
    print(json.dumps({'ok': True, 'changedCount': len(changed)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
