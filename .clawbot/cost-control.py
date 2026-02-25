#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
GUARDS = ROOT / '.clawbot' / 'cost-guardrails.json'
LEDGER = ROOT / '.clawbot' / 'metrics' / 'cost-ledger.json'


def load(p):
    return json.loads(p.read_text()) if p.exists() else {}


def month_key():
    now = datetime.now(timezone.utc)
    return f"{now.year:04d}-{now.month:02d}"


def ensure_ledger():
    if not LEDGER.exists():
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps({'months': {}}, indent=2) + '\n')


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'check'
    task_type = sys.argv[2] if len(sys.argv) > 2 else 'default'

    g = load(GUARDS)
    enabled = g.get('enabled', True)
    ensure_ledger()
    ledger = load(LEDGER)
    months = ledger.setdefault('months', {})
    mk = month_key()
    bucket = months.setdefault(mk, {'spentUsd': 0.0, 'events': []})

    monthly_budget = float(g.get('monthlyBudgetUsd', 120))
    warning = float(g.get('warningThresholdUsd', 90))
    hard_stop = float(g.get('hardStopThresholdUsd', monthly_budget))
    default_est = float(g.get('defaultEstimatedCostPerTaskUsd', 1.5))
    est_map = g.get('taskTypeEstimateUsd', {})
    est = float(est_map.get(task_type, default_est))

    if mode == 'reserve' and enabled:
        projected = float(bucket['spentUsd']) + est
        if projected > hard_stop:
            print(json.dumps({'ok': False, 'action': 'deny', 'reason': 'hard-stop-budget', 'spentUsd': bucket['spentUsd'], 'projectedUsd': projected}))
            return
        bucket['spentUsd'] = projected
        bucket['events'].append({'ts': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'taskType': task_type, 'amountUsd': est, 'mode': 'reserve'})
        LEDGER.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n')

    spent = float(bucket['spentUsd'])
    level = 'ok'
    if spent >= hard_stop:
        level = 'hard-stop'
    elif spent >= warning:
        level = 'warning'

    print(json.dumps({'ok': True, 'enabled': enabled, 'month': mk, 'spentUsd': spent, 'level': level, 'estimatedThisTaskUsd': est}, ensure_ascii=False))


if __name__ == '__main__':
    main()
