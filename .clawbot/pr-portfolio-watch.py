#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS_CFG = ROOT / '.clawbot' / 'context' / 'repos.json'
OUT_JSON = ROOT / '.clawbot' / 'metrics' / 'pr-portfolio-watch.json'
OUT_MD = ROOT / '.clawbot' / 'metrics' / 'pr-portfolio-watch.md'


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def run_gh(args):
    p = subprocess.run(['gh', *args], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout)
    except Exception:
        return None


def detect_repo_slug(path):
    p = subprocess.run(['git', '-C', path, 'remote', 'get-url', 'origin'], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    url = (p.stdout or '').strip()
    # supports https://github.com/owner/repo(.git) and git@github.com:owner/repo(.git)
    if 'github.com' not in url:
        return None
    tail = url.split('github.com')[-1].lstrip(':/')
    if tail.endswith('.git'):
        tail = tail[:-4]
    parts = tail.split('/')
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[1]}"
    return None


def pr_status(repo_slug):
    prs = run_gh(['pr', 'list', '--repo', repo_slug, '--state', 'open', '--limit', '20', '--json', 'number,title,url,isDraft,reviewDecision'])
    if prs is None:
        return {'ok': False, 'error': 'gh-pr-list-failed'}

    items = []
    ready = 0
    for pr in prs:
        num = pr.get('number')
        checks = run_gh(['pr', 'checks', str(num), '--repo', repo_slug, '--json', 'name,state,link'])
        ci = 'unknown'
        if isinstance(checks, list) and checks:
            states = [str(c.get('state', '')).lower() for c in checks]
            if any(s in ('fail', 'failure', 'error', 'cancel') for s in states):
                ci = 'failing'
            elif any(s in ('pending', 'queued', 'in_progress') for s in states):
                ci = 'pending'
            elif all(s in ('pass', 'success', 'skipping', 'skipped') for s in states):
                ci = 'passing'
        elif isinstance(checks, list) and not checks:
            ci = 'unknown'

        review = str(pr.get('reviewDecision') or '').upper()
        draft = bool(pr.get('isDraft'))
        merge_ready = (not draft) and (review == 'APPROVED') and (ci == 'passing')
        if merge_ready:
            ready += 1

        items.append({
            'number': num,
            'title': pr.get('title'),
            'url': pr.get('url'),
            'draft': draft,
            'reviewDecision': review,
            'ci': ci,
            'mergeReady': merge_ready,
        })

    return {'ok': True, 'openCount': len(items), 'mergeReadyCount': ready, 'items': items}


def main():
    cfg = load(REPOS_CFG, {'repos': {}})
    rows = []
    total_open = 0
    total_ready = 0

    for key, rcfg in cfg.get('repos', {}).items():
        path = rcfg.get('path')
        if not path:
            continue
        slug = detect_repo_slug(path)
        if not slug:
            rows.append({'repoKey': key, 'ok': False, 'error': 'missing-or-non-github-origin'})
            continue
        st = pr_status(slug)
        row = {'repoKey': key, 'repo': slug, **st}
        rows.append(row)
        if st.get('ok'):
            total_open += int(st.get('openCount', 0))
            total_ready += int(st.get('mergeReadyCount', 0))

    payload = {
        'updatedAt': now_iso(),
        'totalOpenPrs': total_open,
        'totalMergeReadyPrs': total_ready,
        'repos': rows,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')

    lines = [
        '# PR Portfolio Watch',
        '',
        f"- Updated: {payload['updatedAt']}",
        f"- Open PRs: {total_open}",
        f"- Merge-ready PRs: {total_ready}",
        '',
        '## Repos',
    ]
    for r in rows:
        if not r.get('ok'):
            lines.append(f"- {r.get('repoKey')}: ERROR {r.get('error')}")
            continue
        lines.append(f"- {r.get('repoKey')} ({r.get('repo')}): open={r.get('openCount')} ready={r.get('mergeReadyCount')}")
        for pr in r.get('items', [])[:5]:
            lines.append(f"  - PR #{pr['number']} · ci={pr['ci']} · review={pr['reviewDecision'] or 'NONE'} · ready={pr['mergeReady']}")

    OUT_MD.write_text('\n'.join(lines) + '\n')
    print(json.dumps({'ok': True, 'open': total_open, 'ready': total_ready, 'path': str(OUT_MD)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
