#!/usr/bin/env python3
import argparse
import json
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKLOG = ROOT / '.clawbot' / 'queue' / 'backlog.json'
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
TRIAGE = ROOT / '.clawbot' / 'update-triage.py'
SUPERVISOR = ROOT / '.clawbot' / 'run-supervisor.sh'
CHECKER = ROOT / '.clawbot' / 'check-tasks.sh'
RUN_WORKER = ROOT / '.clawbot' / 'run-worker.sh'
CLASSIFY_TASK = ROOT / '.clawbot' / 'classify-task.py'
SELECT_WORKER = ROOT / '.clawbot' / 'select-worker.py'
COST_CONTROL = ROOT / '.clawbot' / 'cost-control.py'
CLOSE_BY_GATES = ROOT / '.clawbot' / 'close-by-gates.py'
QUALITY_SCORE = ROOT / '.clawbot' / 'quality-score.py'
MODEL_FEEDBACK = ROOT / '.clawbot' / 'model-feedback.py'
MERGE_READINESS = ROOT / '.clawbot' / 'merge-readiness.py'
AUTO_CLOSE_MERGED = ROOT / '.clawbot' / 'auto-close-merged.py'
RELEASE_READINESS = ROOT / '.clawbot' / 'release-readiness.py'
APPROVAL_INBOX = ROOT / '.clawbot' / 'approval-inbox.py'
CONTEXT_ROUTER = ROOT / '.clawbot' / 'context-router.py'
OVERRIDES = ROOT / '.clawbot' / 'routing-overrides.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def run_json(cmd):
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def load_json(path):
    return json.loads(path.read_text()) if path.exists() else {}


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true', help='execute worker for promoted task')
    args = parser.parse_args()

    triage_payload = run_json([str(TRIAGE)])
    next_task_wrap = triage_payload.get('nextTask', {})
    next_task = next_task_wrap.get('nextTask') if next_task_wrap.get('hasActionableTask') else None

    promoted = None
    executed = None

    tasks_data = load_json(TASKS)
    tasks = tasks_data.get('tasks', [])

    # Fallback candidate: resume first running task with workerCommand
    fallback_running = next(
        (t for t in tasks if t.get('status') == 'running' and t.get('workerCommand')),
        None,
    )

    if next_task:
        existing = next((t for t in tasks if t.get('id') == next_task.get('id')), None)

        if not existing:
            eta = (datetime.now(timezone.utc) + timedelta(minutes=20)).strftime('%Y-%m-%dT%H:%M:%SZ')
            promoted = {
                'id': next_task.get('id'),
                'title': next_task.get('title', 'Untitled task'),
                'status': 'running',
                'branch': f"feat/{next_task.get('id')}",
                'pr': None,
                'ci': 'pending',
                'retries': 0,
                'maxRetries': 3,
                'updatedAt': now_iso(),
                'owner': 'Mantis',
                'eta': eta,
                'priority': next_task.get('priority', 'medium'),
                'note': 'Promoted automatically by orchestrate-cycle.',
            }
            if next_task.get('workerCommand'):
                promoted['workerCommand'] = next_task.get('workerCommand')
            tasks.append(promoted)
            tasks_data['tasks'] = tasks
            save_json(TASKS, tasks_data)

        target = promoted if promoted else existing

        # Classify task type with confidence threshold + optional human override
        route_needs_approval = False
        if target:
            # Build runtime context trace for selected task/repo
            try:
                run_json([str(CONTEXT_ROUTER), '--task-id', target['id'], '--print-json'])
            except Exception:
                pass

            cls = run_json([str(CLASSIFY_TASK), target['id']])
            if cls.get('ok'):
                target['taskType'] = cls.get('taskType', 'default')
                target['classification'] = {
                    'predictedType': cls.get('predictedType'),
                    'confidence': cls.get('confidence'),
                    'threshold': cls.get('threshold'),
                    'autoRoute': cls.get('autoRoute')
                }

            overrides = load_json(OVERRIDES).get('overrides', {})
            ov = overrides.get(target['id'])
            if ov and ov.get('taskType'):
                target['taskType'] = ov['taskType']
                target['routeReason'] = 'human-override'
                target['override'] = ov
                route_needs_approval = False
            else:
                # If confidence is below threshold, require explicit override before executing
                if target.get('classification') and not target['classification'].get('autoRoute', False):
                    route_needs_approval = True
                    target['routeReason'] = 'needs-human-override'

            if not target.get('workerCommand') and not route_needs_approval:
                sel = run_json([str(SELECT_WORKER), target['id']])
                if sel.get('ok') and sel.get('workerCommand'):
                    target['workerCommand'] = sel['workerCommand']
                    target['modelHint'] = sel.get('modelHint', 'codex')
                    target['routeReason'] = sel.get('reason', target.get('routeReason', 'policy-route'))

            tasks_data = load_json(TASKS)
            for t in tasks_data.get('tasks', []):
                if t.get('id') == target['id']:
                    t.update({
                        'taskType': target.get('taskType', t.get('taskType', 'default')),
                        'classification': target.get('classification', t.get('classification')),
                        'workerCommand': target.get('workerCommand', t.get('workerCommand')),
                        'modelHint': target.get('modelHint', t.get('modelHint')),
                        'routeReason': target.get('routeReason', t.get('routeReason')),
                        'override': target.get('override', t.get('override')),
                    })
                    if route_needs_approval:
                        t['status'] = 'blocked'
                        t['owner'] = t.get('owner', 'UNASSIGNED')
                        t['eta'] = t.get('eta', 'NO_ETA')
                        t['note'] = 'Routing confidence below threshold. Requires human override via .clawbot/apply-override.py.'
            save_json(TASKS, tasks_data)

        if args.execute and target and target.get('workerCommand') and not route_needs_approval:
            # Cost guardrail reserve before execution
            task_type = str(target.get('taskType') or target.get('type') or 'default').lower()
            cc = run_json([str(COST_CONTROL), 'reserve', task_type])
            if cc.get('ok') is False and cc.get('action') == 'deny':
                executed = {
                    'taskId': target['id'],
                    'returncode': 99,
                    'stdout': '',
                    'stderr': f"Execution denied by cost guardrail: {cc.get('reason')}",
                    'mode': 'cost-guardrail-deny',
                }
            else:
                cmd = [str(RUN_WORKER), target['id'], 'main', target['workerCommand']]
                proc = subprocess.run(cmd, text=True, capture_output=True)
                executed = {
                    'taskId': target['id'],
                    'returncode': proc.returncode,
                    'stdout': proc.stdout.strip()[-400:],
                    'stderr': proc.stderr.strip()[-400:],
                }

                # mark backlog item in-progress to avoid duplicate promotions
                backlog = load_json(BACKLOG)
                for item in backlog.get('items', []):
                    if item.get('id') == target['id']:
                        item['status'] = 'in-progress'
                save_json(BACKLOG, backlog)

    elif args.execute and fallback_running:
        task_type = str(fallback_running.get('taskType') or fallback_running.get('type') or 'default').lower()
        cc = run_json([str(COST_CONTROL), 'reserve', task_type])
        if cc.get('ok') is False and cc.get('action') == 'deny':
            executed = {
                'taskId': fallback_running['id'],
                'returncode': 99,
                'stdout': '',
                'stderr': f"Execution denied by cost guardrail: {cc.get('reason')}",
                'mode': 'resume-running-task-denied',
            }
        else:
            cmd = [str(RUN_WORKER), fallback_running['id'], 'main', fallback_running['workerCommand']]
            proc = subprocess.run(cmd, text=True, capture_output=True)
            executed = {
                'taskId': fallback_running['id'],
                'returncode': proc.returncode,
                'stdout': proc.stdout.strip()[-400:],
                'stderr': proc.stderr.strip()[-400:],
                'mode': 'resume-running-task',
            }

    # Always run supervisor + gates + scoring + model-feedback + checker after cycle
    subprocess.run([str(SUPERVISOR)], check=False)
    gates = run_json([str(CLOSE_BY_GATES)])
    quality = run_json([str(QUALITY_SCORE)])
    feedback = run_json([str(MODEL_FEEDBACK)])
    merge_readiness = run_json([str(MERGE_READINESS)])
    auto_close = run_json([str(AUTO_CLOSE_MERGED)])
    release_readiness = run_json([str(RELEASE_READINESS)])
    inbox = run_json([str(APPROVAL_INBOX)])
    checker = run_json([str(CHECKER)])

    print(json.dumps({
        'ok': True,
        'generatedAt': now_iso(),
        'promoted': promoted,
        'executed': executed,
        'gates': gates,
        'quality': quality,
        'feedback': feedback,
        'mergeReadiness': merge_readiness,
        'autoClose': auto_close,
        'releaseReadiness': release_readiness,
        'approvalInbox': inbox,
        'checker': {
            'total': checker.get('total'),
            'running': checker.get('running'),
            'blocked': checker.get('blocked'),
            'done': checker.get('done'),
        }
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
