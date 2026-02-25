#!/usr/bin/env python3
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / '.clawbot' / 'metrics' / 'portfolio-dashboard.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'portfolio-digest.md'


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def main():
    dash = load(DASH, {'repos': []})
    repos = dash.get('repos', [])

    total_repos = len(repos)
    healthy = [r for r in repos if r.get('ok')]
    unhealthy = [r for r in repos if not r.get('ok')]

    blocked_sum = sum(int(r.get('blocked', 0) or 0) for r in healthy)
    running_sum = sum(int(r.get('running', 0) or 0) for r in healthy)
    done_sum = sum(int(r.get('done', 0) or 0) for r in healthy)

    lines = [
        '# Portfolio Executive Digest',
        '',
        f'- Generated (UTC): {datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}',
        f'- Repos tracked: {total_repos}',
        f'- Healthy: {len(healthy)} | Unhealthy: {len(unhealthy)}',
        f'- Aggregate: running={running_sum}, blocked={blocked_sum}, done={done_sum}',
        '',
        '## Repo status',
    ]

    for r in repos:
        if r.get('ok'):
            lines.append(f"- {r.get('repoKey')}: running={r.get('running')} blocked={r.get('blocked')} done={r.get('done')}")
        else:
            lines.append(f"- {r.get('repoKey')}: ERROR {r.get('error')}")

    lines += ['', '## Next action']
    if unhealthy:
        lines.append('- Fix checker/activation in unhealthy repos first.')
    elif blocked_sum > 0:
        lines.append('- Clear blockers with owner+ETA before adding new tasks.')
    else:
        lines.append('- Advance next highest-priority tasks across repos.')

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text('\n'.join(lines) + '\n')

    print(json.dumps({
        'ok': True,
        'path': str(OUT),
        'repos': total_repos,
        'healthy': len(healthy),
        'blockedAggregate': blocked_sum
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
