#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLOBAL_CTX = ROOT / '.clawbot' / 'context' / 'global-context.json'
REPOS_CFG = ROOT / '.clawbot' / 'context' / 'repos.json'
TASKS = ROOT / '.clawbot' / 'active-tasks.json'
OUT = ROOT / '.clawbot' / 'context' / 'runtime-context.json'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', dest='repo_key', default=None)
    ap.add_argument('--task-id', dest='task_id', default=None)
    ap.add_argument('--print-json', action='store_true')
    args = ap.parse_args()

    global_ctx = load(GLOBAL_CTX, {})
    repos_cfg = load(REPOS_CFG, {'repos': {}, 'defaultRepo': None})
    tasks = load(TASKS, {'tasks': []}).get('tasks', [])

    task = next((t for t in tasks if t.get('id') == args.task_id), None) if args.task_id else None

    repo_key = args.repo_key or (task.get('repoKey') if task else None) or repos_cfg.get('defaultRepo')
    repo_cfg = repos_cfg.get('repos', {}).get(repo_key, {}) if repo_key else {}

    repo_ctx = {}
    ctx_file = repo_cfg.get('contextFile')
    if ctx_file:
        repo_ctx = load(Path(ctx_file), {})

    runtime = {
        'generatedAt': now_iso(),
        'repoKey': repo_key,
        'repoPath': repo_cfg.get('path'),
        'riskProfile': repo_cfg.get('riskProfile', 'unknown'),
        'globalContext': global_ctx,
        'repoContext': repo_ctx,
        'taskContext': task or {},
        'selectionReason': {
            'repoFromArg': bool(args.repo_key),
            'repoFromTask': bool(task and task.get('repoKey')),
            'usedDefaultRepo': not args.repo_key and not (task and task.get('repoKey'))
        }
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(runtime, indent=2, ensure_ascii=False) + '\n')

    if args.print_json:
        print(json.dumps({'ok': True, 'runtimePath': str(OUT), 'repoKey': repo_key}, ensure_ascii=False))
    else:
        print(str(OUT))


if __name__ == '__main__':
    main()
