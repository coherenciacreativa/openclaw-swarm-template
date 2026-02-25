#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / '.clawbot' / 'reliability-policy.json'
STATE = ROOT / '.clawbot' / 'metrics' / 'reliability-state.json'
INCIDENT = ROOT / '.clawbot' / 'metrics' / 'incident-latest.md'
DLQ = ROOT / '.clawbot' / 'queue' / 'dlq.jsonl'

CHECK_COMMANDS = [
    ['python3', str(ROOT / '.clawbot' / 'update-triage.py')],
    ['bash', str(ROOT / '.clawbot' / 'run-supervisor.sh')],
    ['bash', str(ROOT / '.clawbot' / 'check-tasks.sh')],
    ['python3', str(ROOT / '.clawbot' / 'orchestrate-cycle.py')],
]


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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def append_jsonl(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')


def backoff_seconds(base, retries, max_backoff):
    val = base * (2 ** max(0, retries - 1))
    return min(max_backoff, val)


def run_cmd(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, (p.stdout or '').strip(), (p.stderr or '').strip()


def main():
    pol = load(POLICY, {
        'maxRetries': 5,
        'baseBackoffSeconds': 30,
        'maxBackoffSeconds': 1800,
        'dlqPath': '.clawbot/queue/dlq.jsonl',
        'incidentPath': '.clawbot/metrics/incident-latest.md',
    })

    st = load(STATE, {'consecutiveFailures': 0, 'lastOkAt': None, 'lastRunAt': None, 'nextRetryNotBefore': None})
    now = datetime.now(timezone.utc)

    nrb = st.get('nextRetryNotBefore')
    if nrb:
        try:
            nrb_dt = datetime.fromisoformat(nrb.replace('Z', '+00:00'))
            if now < nrb_dt:
                print(json.dumps({'ok': True, 'skipped': True, 'reason': 'backoff-window'}))
                return
        except Exception:
            pass

    failures = []
    for cmd in CHECK_COMMANDS:
        rc, out, err = run_cmd(cmd)
        if rc != 0:
            failures.append({'cmd': ' '.join(cmd), 'rc': rc, 'stdout': out[-400:], 'stderr': err[-400:]})

    st['lastRunAt'] = now_iso()

    if not failures:
        st['consecutiveFailures'] = 0
        st['lastOkAt'] = now_iso()
        st['nextRetryNotBefore'] = None
        save(STATE, st)
        print(json.dumps({'ok': True, 'failures': 0}, ensure_ascii=False))
        return

    # Fail path
    st['consecutiveFailures'] = int(st.get('consecutiveFailures', 0)) + 1
    retries = st['consecutiveFailures']
    wait_s = backoff_seconds(int(pol.get('baseBackoffSeconds', 30)), retries, int(pol.get('maxBackoffSeconds', 1800)))
    nrb_dt = now + __import__('datetime').timedelta(seconds=wait_s)
    st['nextRetryNotBefore'] = nrb_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    save(STATE, st)

    incident_lines = [
        '# Incident Snapshot',
        f'- Time: {now_iso()}',
        f'- Consecutive failures: {retries}',
        f'- Next retry not before: {st["nextRetryNotBefore"]}',
        '',
        '## Failed checks',
    ]
    for f in failures:
        incident_lines.append(f"- cmd: `{f['cmd']}` rc={f['rc']}")
    INCIDENT.parent.mkdir(parents=True, exist_ok=True)
    INCIDENT.write_text('\n'.join(incident_lines) + '\n')

    if retries >= int(pol.get('maxRetries', 5)):
        append_jsonl(DLQ, {
            'ts': now_iso(),
            'type': 'watchdog-hard-failure',
            'retries': retries,
            'failures': failures,
            'incidentPath': str(INCIDENT)
        })

    print(json.dumps({'ok': False, 'failures': len(failures), 'consecutiveFailures': retries, 'nextRetryNotBefore': st['nextRetryNotBefore']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
