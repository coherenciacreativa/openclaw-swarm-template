#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / ".clawbot" / "check-tasks.sh"
SUPERVISOR_ACTIONS = ROOT / ".clawbot" / "supervisor-actions.md"


def run_checker():
    out = subprocess.check_output([str(CHECKER)], text=True)
    return json.loads(out)


def read_supervisor_actions():
    if not SUPERVISOR_ACTIONS.exists():
        return []
    lines = [ln.strip() for ln in SUPERVISOR_ACTIONS.read_text().splitlines()]
    return [ln for ln in lines if ln.startswith("-")]


def severity(summary):
    if summary.get("blocked", 0) > 0:
        return "blocker"
    if summary.get("running", 0) > 0 and summary.get("done", 0) == 0:
        return "warning"
    return "info"


def fmt_task(task):
    s = task.get("status", "unknown")
    emoji = {"done": "✅", "running": "🔄", "blocked": "⚠️"}.get(s, "•")
    ci = task.get("ci", "unknown")
    pr = task.get("pr")
    pr_txt = f"PR #{pr}" if isinstance(pr, int) else "sin PR"
    return f"{emoji} {task.get('id')}: {s} · {pr_txt} · CI: {ci}"


def main():
    summary = run_checker()
    actions = read_supervisor_actions()

    sev = severity(summary)
    sev_emoji = {"info": "ℹ️", "warning": "⚠️", "blocker": "🚨"}[sev]

    header = f"{sev_emoji} Swarm status · {datetime.now(timezone.utc).strftime('%H:%M UTC')}"
    counts = (
        f"Total: {summary.get('total',0)} · "
        f"Running: {summary.get('running',0)} · "
        f"Blocked: {summary.get('blocked',0)} · "
        f"Done: {summary.get('done',0)}"
    )

    task_lines = [fmt_task(t) for t in summary.get("tasks", [])]
    next_action = ""
    if summary.get("blocked", 0) > 0:
        next_action = "Siguiente acción: resolver el primer bloqueador y reintentar ciclo."
    elif summary.get("running", 0) > 0:
        next_action = "Siguiente acción: exigir 1 micro-commit verificable por tarea en running."
    else:
        next_action = "Siguiente acción: tomar una nueva tarea del backlog y arrancar ejecución."

    out = [header, counts, "", "Tareas:"]
    out.extend(task_lines if task_lines else ["- (sin tareas)"])

    if actions:
        out.extend(["", "Acciones del supervisor:"])
        out.extend(actions[:3])

    out.extend(["", next_action])
    print("\n".join(out))


if __name__ == "__main__":
    main()
