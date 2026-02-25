#!/usr/bin/env python3
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TASKS_PATH = ROOT / '.clawbot' / 'active-tasks.json'
BACKLOG_PATH = ROOT / '.clawbot' / 'queue' / 'backlog.json'
CTX_PATH = ROOT / '.clawbot' / 'context' / 'business-context.json'
RUNTIME_CTX_PATH = ROOT / '.clawbot' / 'context' / 'runtime-context.json'
CONTEXT_ROUTER = ROOT / '.clawbot' / 'context-router.py'
OUT_DIR = ROOT / '.clawbot' / 'prompts'
CHECKLIST = ROOT / '.clawbot' / 'done-checklist.md'


def load_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else {}


def to_bullets(items, fallback='(none)'):
    if not items:
        return f'- {fallback}'
    return '\n'.join(f'- {i}' for i in items)


def find_backlog_item(task_id, backlog):
    items = backlog.get('items', []) if isinstance(backlog, dict) else []
    return next((i for i in items if i.get('id') == task_id), None)


def resolve_acceptance(task, backlog_item):
    if isinstance(task.get('acceptance'), list) and task.get('acceptance'):
        return task['acceptance'], 'active-tasks.json'
    if backlog_item and isinstance(backlog_item.get('acceptance'), list) and backlog_item.get('acceptance'):
        return backlog_item['acceptance'], 'queue/backlog.json'
    return ['No explicit acceptance criteria found; align with task objective and done checklist.'], 'fallback'


def build_risk_checklist(task, ctx):
    security = ctx.get('constraints', {}).get('security', []) or []
    delivery = ctx.get('constraints', {}).get('delivery', []) or []
    quality = ctx.get('qualityGates', {}) or {}

    return [
        f"[ ] Scope creep risk controlled (task: {task.get('id', 'unknown')})",
        f"[ ] Security constraints reviewed ({', '.join(security) if security else 'none listed'})",
        f"[ ] Delivery constraints reviewed ({', '.join(delivery) if delivery else 'none listed'})",
        f"[ ] PR requirement considered ({quality.get('requiresPr', False)})",
        f"[ ] CI requirement considered ({quality.get('requiresCi', False)})",
        "[ ] Rollback or mitigation approach identified for high-impact changes",
    ]


def resolve_runtime_context(task_id):
    if not CONTEXT_ROUTER.exists():
        return {}
    try:
        subprocess.run(
            ['python3', str(CONTEXT_ROUTER), '--task-id', task_id, '--print-json'],
            check=False,
            capture_output=True,
            text=True,
        )
    except Exception:
        return {}
    return load_json(RUNTIME_CTX_PATH)


def main():
    if len(sys.argv) < 2:
        print('Usage: build-prompt.py <task-id> [--print-json]')
        sys.exit(1)

    task_id = sys.argv[1]
    print_json = '--print-json' in sys.argv[2:]
    tasks = load_json(TASKS_PATH).get('tasks', [])
    backlog = load_json(BACKLOG_PATH)
    base_ctx = load_json(CTX_PATH)

    task = next((t for t in tasks if t.get('id') == task_id), None)
    if not task:
        print(f'ERROR: task {task_id} not found')
        sys.exit(2)

    runtime_ctx = resolve_runtime_context(task_id)
    repo_ctx = runtime_ctx.get('repoContext') if isinstance(runtime_ctx, dict) else {}
    ctx = repo_ctx if isinstance(repo_ctx, dict) and repo_ctx else base_ctx

    backlog_item = find_backlog_item(task_id, backlog)
    acceptance, acceptance_source = resolve_acceptance(task, backlog_item)
    risk_items = build_risk_checklist(task, ctx)

    checklist_text = CHECKLIST.read_text() if CHECKLIST.exists() else '- Done checklist missing.'
    ts = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prompt_path = OUT_DIR / f'{task_id}.md'
    metadata_path = OUT_DIR / f'{task_id}.meta.json'

    metadata = {
        'taskId': task_id,
        'generatedAt': ts,
        'outputPath': str(prompt_path.relative_to(ROOT)),
        'metadataPath': str(metadata_path.relative_to(ROOT)),
        'acceptanceCriteriaSource': acceptance_source,
        'sourceFiles': [
            str(TASKS_PATH.relative_to(ROOT)),
            str(BACKLOG_PATH.relative_to(ROOT)),
            str(CTX_PATH.relative_to(ROOT)),
            str(RUNTIME_CTX_PATH.relative_to(ROOT)),
            str(CHECKLIST.relative_to(ROOT)),
        ],
        'repoKey': runtime_ctx.get('repoKey') if isinstance(runtime_ctx, dict) else None,
        'repoPath': runtime_ctx.get('repoPath') if isinstance(runtime_ctx, dict) else None,
    }

    signature_payload = json.dumps(
        {
            'task': task,
            'backlog': backlog_item,
            'context': ctx,
            'acceptance': acceptance,
            'risk': risk_items,
        },
        sort_keys=True,
    )
    metadata['buildSignature'] = hashlib.sha256(signature_payload.encode('utf-8')).hexdigest()

    prompt = f"""# Worker Prompt ({task_id})

Generated: {ts}

## Objective
{task.get('title', '(no title)')}

## Task Metadata
- ID: {task_id}
- Branch: {task.get('branch', '(unset)')}
- Status: {task.get('status', 'unknown')}
- Note: {task.get('note', '')}

## Context Routing
- Repo Key: {metadata.get('repoKey') or 'default'}
- Repo Path: {metadata.get('repoPath') or '(local)'}

## Business Context
- Product: {ctx.get('product', {}).get('name', 'unknown')}
- Stage: {ctx.get('product', {}).get('stage', 'unknown')}
- Goals: {', '.join(ctx.get('product', {}).get('goals', [])) or '(none)'}

## Constraints
- Security: {', '.join(ctx.get('constraints', {}).get('security', [])) or '(none)'}
- Delivery: {', '.join(ctx.get('constraints', {}).get('delivery', [])) or '(none)'}

## Quality Gates
- Requires PR: {ctx.get('qualityGates', {}).get('requiresPr', False)}
- Requires CI: {ctx.get('qualityGates', {}).get('requiresCi', False)}
- Requires Done Checklist: {ctx.get('qualityGates', {}).get('requiresDoneChecklist', False)}

## Acceptance Criteria
Source: `{acceptance_source}`
{to_bullets(acceptance)}

## Risk Checklist
{to_bullets(risk_items)}

## Done Checklist
{checklist_text}

## Build Metadata
- Output Path: `{metadata['outputPath']}`
- Metadata Path: `{metadata['metadataPath']}`
- Build Signature: `{metadata['buildSignature']}`

## Execution Rules
1. Produce a small verifiable commit.
2. If blocked, write explicit blocker + owner + ETA in task note.
3. Keep changes scoped to task objective.
"""

    prompt_path.write_text(prompt)
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + '\n')

    # Preserve legacy behavior (print prompt path), while exposing metadata path too.
    if print_json:
        print(json.dumps({
            'promptPath': str(prompt_path),
            'metadataPath': str(metadata_path),
            'taskId': task_id,
            'buildSignature': metadata['buildSignature']
        }, ensure_ascii=False))
    else:
        print(str(prompt_path))
        print(str(metadata_path))


if __name__ == '__main__':
    main()
