#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = ROOT / '.clawbot' / 'context' / 'repos.json'
OUT_MD = ROOT / '.clawbot' / 'metrics' / 'portfolio-dashboard.md'
OUT_JSON = ROOT / '.clawbot' / 'metrics' / 'portfolio-dashboard.json'


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def run_checker(repo_path: str):
    checker = Path(repo_path) / '.clawbot' / 'check-tasks.sh'
    if not checker.exists():
        return {'ok': False, 'error': 'checker-missing'}
    p = subprocess.run(['bash', str(checker)], capture_output=True, text=True)
    if p.returncode != 0:
        return {'ok': False, 'error': (p.stderr or p.stdout).strip()[:200]}
    try:
        j = json.loads(p.stdout)
        return {
            'ok': True,
            'total': j.get('total', 0),
            'running': j.get('running', 0),
            'blocked': j.get('blocked', 0),
            'done': j.get('done', 0),
        }
    except Exception:
        return {'ok': False, 'error': 'invalid-checker-json'}


def main():
    cfg = load(REPOS, {'repos': {}})
    repos = cfg.get('repos', {})

    rows = []
    for key, rcfg in repos.items():
        path = rcfg.get('path')
        if not path:
            continue
        st = run_checker(path)
        rows.append({
            'repoKey': key,
            'path': path,
            'riskProfile': rcfg.get('riskProfile', 'unknown'),
            **st
        })

    payload = {
        'updatedAt': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'repos': rows
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')

    lines = ['# Portfolio Dashboard', '', f"- Updated: {payload['updatedAt']}", '']
    for r in rows:
        if r.get('ok'):
            lines.append(f"- {r['repoKey']} ({r['riskProfile']}): total={r['total']} running={r['running']} blocked={r['blocked']} done={r['done']}")
        else:
            lines.append(f"- {r['repoKey']} ({r['riskProfile']}): ERROR {r.get('error')}")

    OUT_MD.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'ok': True, 'repoCount': len(rows), 'path': str(OUT_MD)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
