#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / '.clawbot' / 'queue' / 'approval-callbacks.jsonl'
STATE = ROOT / '.clawbot' / 'queue' / 'approval-callbacks.state.json'
RESULTS = ROOT / '.clawbot' / 'queue' / 'approval-callback-results.jsonl'
HANDLER = ROOT / '.clawbot' / 'handle-approval-callback.py'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load_state():
    if not STATE.exists():
        return {'offset': 0}
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {'offset': 0}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + '\n')


def append_result(obj):
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open('a') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')


def main():
    if not QUEUE.exists():
        print(json.dumps({'ok': True, 'processed': 0, 'note': 'no queue file'}))
        return

    state = load_state()
    offset = int(state.get('offset', 0))

    lines = QUEUE.read_text().splitlines()
    new_lines = lines[offset:]
    processed = 0

    for ln in new_lines:
        ln = ln.strip()
        if not ln:
            offset += 1
            continue
        try:
            item = json.loads(ln)
            callback_data = item.get('callback_data', '')
        except Exception:
            callback_data = ln

        p = subprocess.run(['python3', str(HANDLER), callback_data], capture_output=True, text=True)
        append_result({
            'ts': now_iso(),
            'callback_data': callback_data,
            'returncode': p.returncode,
            'stdout': (p.stdout or '').strip(),
            'stderr': (p.stderr or '').strip(),
        })
        processed += 1
        offset += 1

    save_state({'offset': offset})
    print(json.dumps({'ok': True, 'processed': processed, 'offset': offset}, ensure_ascii=False))


if __name__ == '__main__':
    main()
