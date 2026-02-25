#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / '.clawbot' / 'queue' / 'approval-inbox.json'
STATE = ROOT / '.clawbot' / 'queue' / 'approval-notify-state.json'
OUT = ROOT / '.clawbot' / 'queue' / 'approval-notify-payload.json'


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


def make_buttons(task_id):
    return [
        [
            {"text": f"✅ Approve {task_id} (ops)", "callback_data": f"approve:{task_id}:ops"},
            {"text": f"✅ Approve {task_id} (backend)", "callback_data": f"approve:{task_id}:backend"}
        ],
        [
            {"text": f"❌ Reject {task_id}", "callback_data": f"reject:{task_id}"}
        ]
    ]


def main():
    inbox = load(INBOX, {'items': []})
    state = load(STATE, {'sentTaskIds': []})

    sent = set(state.get('sentTaskIds', []))
    items = inbox.get('items', [])
    unsent = [i for i in items if i.get('taskId') and i.get('taskId') not in sent]

    payload = {
        'updatedAt': now_iso(),
        'hasNew': bool(unsent),
        'items': []
    }

    for it in unsent:
        tid = it.get('taskId')
        text = (
            f"⚠️ Approval needed for {tid}\n"
            f"Title: {it.get('title','(no title)')}\n"
            f"Predicted: {it.get('predictedType')} (conf {it.get('confidence')}, threshold {it.get('threshold')})\n"
            f"Owner: {it.get('owner','UNASSIGNED')} · ETA: {it.get('eta','NO_ETA')}\n"
            f"Why blocked: low-confidence routing requires human override."
        )
        payload['items'].append({
            'taskId': tid,
            'text': text,
            'buttons': make_buttons(tid)
        })

    save(OUT, payload)

    # Mark sent now so we don't spam repeated alerts for same item
    for it in unsent:
        sent.add(it.get('taskId'))
    save(STATE, {'sentTaskIds': sorted(x for x in sent if x)})

    print(json.dumps({'ok': True, 'newCount': len(unsent), 'payloadPath': str(OUT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
