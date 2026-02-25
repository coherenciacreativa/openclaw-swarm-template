#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS_CFG = ROOT / '.clawbot' / 'context' / 'repos.json'
POLICY = ROOT / '.clawbot' / 'pr-nudge-policy.json'
STATE = ROOT / '.clawbot' / 'metrics' / 'pr-nudge-state.json'
OUT = ROOT / '.clawbot' / 'metrics' / 'pr-nudge-report.json'


def now():
    return datetime.now(timezone.utc)


def now_iso():
    return now().strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_iso(s):
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        return None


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


def gh_json(args):
    p = subprocess.run(['gh', *args], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout)
    except Exception:
        return None


def gh_ok(args):
    p = subprocess.run(['gh', *args], capture_output=True, text=True)
    return p.returncode == 0


def origin_to_slug(path):
    p = subprocess.run(['git', '-C', path, 'remote', 'get-url', 'origin'], capture_output=True, text=True)
    if p.returncode != 0:
        return None
    url = (p.stdout or '').strip()
    if 'github.com' not in url:
        return None
    tail = url.split('github.com')[-1].lstrip(':/')
    if tail.endswith('.git'):
        tail = tail[:-4]
    parts = tail.split('/')
    if len(parts) < 2:
        return None
    return f"{parts[0]}/{parts[1]}"


def ci_state(repo, pr_number):
    checks = gh_json(['pr', 'checks', str(pr_number), '--repo', repo, '--json', 'name,state'])
    if checks is None:
        return 'unknown'
    if not checks:
        return 'unknown'
    states = [str(c.get('state', '')).lower() for c in checks]
    if any(s in ('fail', 'failure', 'error', 'cancel') for s in states):
        return 'failing'
    if any(s in ('pending', 'queued', 'in_progress') for s in states):
        return 'pending'
    if all(s in ('pass', 'success', 'skipping', 'skipped') for s in states):
        return 'passing'
    return 'unknown'


def build_message(pr, ci):
    review = str(pr.get('reviewDecision') or '').upper()
    draft = bool(pr.get('isDraft'))

    if draft:
        action = 'mark as ready for review when prepared'
    elif ci == 'failing':
        action = 'fix failing CI checks'
    elif ci in ('pending', 'unknown'):
        action = 'wait for CI completion or re-run checks if stuck'
    elif review != 'APPROVED':
        action = 'request/collect review approval'
    else:
        action = 'this PR looks merge-ready'

    return (
        "Automated nudge from swarm ops:\n"
        f"- CI: {ci}\n"
        f"- Review: {review or 'NONE'}\n"
        f"- Draft: {draft}\n"
        f"Next suggested action: {action}."
    )


def main():
    cfg = load(REPOS_CFG, {'repos': {}})
    pol = load(POLICY, {'enabled': True, 'staleMinutes': 120, 'maxCommentsPerRun': 5, 'cooldownHours': 24, 'dryRun': False})
    st = load(STATE, {'last': {}})

    if not pol.get('enabled', True):
        print(json.dumps({'ok': True, 'skipped': True, 'reason': 'disabled'}))
        return

    stale_minutes = int(pol.get('staleMinutes', 120))
    max_comments = int(pol.get('maxCommentsPerRun', 5))
    cooldown_h = int(pol.get('cooldownHours', 24))
    dry_run = bool(pol.get('dryRun', False))

    comments = []
    total_candidates = 0

    for key, rcfg in cfg.get('repos', {}).items():
        path = rcfg.get('path')
        if not path:
            continue
        repo = origin_to_slug(path)
        if not repo:
            continue

        prs = gh_json(['pr', 'list', '--repo', repo, '--state', 'open', '--limit', '20', '--json', 'number,title,url,updatedAt,isDraft,reviewDecision'])
        if prs is None:
            continue

        for pr in prs:
            if len(comments) >= max_comments:
                break

            upd = parse_iso(pr.get('updatedAt', ''))
            if not upd:
                continue

            age_min = (now() - upd).total_seconds() / 60.0
            if age_min < stale_minutes:
                continue

            total_candidates += 1
            pr_key = f"{repo}#{pr.get('number')}"
            last = st.get('last', {}).get(pr_key)
            if last:
                ldt = parse_iso(last)
                if ldt and (now() - ldt) < timedelta(hours=cooldown_h):
                    continue

            ci = ci_state(repo, pr.get('number'))
            msg = build_message(pr, ci)

            ok = True
            if not dry_run:
                ok = gh_ok(['pr', 'comment', str(pr.get('number')), '--repo', repo, '--body', msg])

            if ok:
                st.setdefault('last', {})[pr_key] = now_iso()
                comments.append({
                    'repo': repo,
                    'pr': pr.get('number'),
                    'url': pr.get('url'),
                    'ci': ci,
                    'ageMinutes': round(age_min, 1),
                    'commented': not dry_run,
                    'dryRun': dry_run
                })

    save(STATE, st)
    report = {
        'updatedAt': now_iso(),
        'staleMinutes': stale_minutes,
        'dryRun': dry_run,
        'commentCount': len(comments),
        'candidateCount': total_candidates,
        'comments': comments
    }
    save(OUT, report)
    print(json.dumps({'ok': True, 'commentCount': len(comments), 'candidateCount': total_candidates, 'path': str(OUT)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
