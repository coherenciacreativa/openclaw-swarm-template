#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / '.clawbot' / 'active-tasks.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load():
    return json.loads(TASKS.read_text()) if TASKS.exists() else {"tasks": []}


def save(data):
    TASKS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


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
    success_seen = False
    for r in rollup:
        st = str(r.get('status') or '').upper()
        conc = str(r.get('conclusion') or '').upper()
        if st in {'IN_PROGRESS', 'QUEUED', 'PENDING', 'WAITING'}:
            pending = True
        if conc in {'FAILURE', 'TIMED_OUT', 'CANCELLED', 'ACTION_REQUIRED', 'STARTUP_FAILURE'}:
            failing = True
        if conc in {'SUCCESS', 'NEUTRAL', 'SKIPPED'}:
            success_seen = True
    if failing:
        return 'failing'
    if pending:
        return 'pending'
    if success_seen:
        return 'passing'
    return 'unknown'


def main():
    data = load()
    changed = []

    if subprocess.run(['bash', '-lc', 'command -v gh >/dev/null 2>&1']).returncode != 0:
        print(json.dumps({'ok': True, 'changed': [], 'note': 'gh not installed'}))
        return

    for t in data.get('tasks', []):
        if t.get('status') not in {'running', 'blocked'}:
            continue

        pr = t.get('pr')
        if not isinstance(pr, int):
            continue

        prv = gh_json(['pr', 'view', str(pr), '--json', 'number,state,isDraft,mergedAt,statusCheckRollup,url'])
        if not prv:
            continue

        state = str(prv.get('state') or '').upper()
        merged_at = prv.get('mergedAt')
        ci = ci_state(prv.get('statusCheckRollup'))

        t['prUrl'] = prv.get('url')
        t['ci'] = ci

        # Auto-close gates: merged OR closed+passing
        if merged_at or (state == 'CLOSED' and ci == 'passing'):
            t['status'] = 'done'
            t['updatedAt'] = now_iso()
            t['note'] = f"Auto-closed by gates: PR #{pr} state={state} ci={ci}."
            changed.append({'id': t.get('id'), 'action': 'auto-close', 'pr': pr, 'ci': ci})
        elif ci == 'failing':
            t['status'] = 'blocked'
            t['severity'] = 'high'
            t['updatedAt'] = now_iso()
            t['note'] = f"Blocked by gates: PR #{pr} has failing CI."
            changed.append({'id': t.get('id'), 'action': 'block-failing-ci', 'pr': pr})

    save(data)
    print(json.dumps({'ok': True, 'changed': changed}, ensure_ascii=False))


if __name__ == '__main__':
    main()
