#!/usr/bin/env python3
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_PATH = ROOT / ".clawbot" / "active-tasks.json"
ACTIONS_PATH = ROOT / ".clawbot" / "supervisor-actions.md"
POLICY_PATH = ROOT / ".clawbot" / "retry-policy.json"


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(ts: str):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def load_policy():
    default = {
        "stallWindowMinutes": 15,
        "maxIdleCyclesBeforeBlock": 2,
        "maxRetries": 3,
        "escalation": {
            "requireOwnerAndEtaOnBlock": True,
            "emitEscalationFile": True,
            "escalationFile": ".clawbot/escalations.md",
        },
    }
    if not POLICY_PATH.exists():
        return default
    try:
        user = json.loads(POLICY_PATH.read_text())
    except Exception:
        return default

    merged = default.copy()
    merged.update({k: v for k, v in user.items() if k != "escalation"})
    esc = default["escalation"].copy()
    esc.update(user.get("escalation", {}))
    merged["escalation"] = esc
    return merged


def recent_commit_exists(minutes: int) -> bool:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ROOT), "log", f"--since={minutes} minutes ago", "--oneline", "-n", "1"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return bool(out)
    except Exception:
        return False


def append_escalations(escalation_file: Path, blocked_tasks):
    if not blocked_tasks:
        return
    lines = ["", f"## {now_iso()}"]
    for t in blocked_tasks:
        owner = t.get("owner") or "UNASSIGNED"
        eta = t.get("eta") or "NO_ETA"
        lines.append(f"- 🚨 `{t.get('id')}` blocked. owner={owner} eta={eta}. note={t.get('note','')}")
    if not escalation_file.exists():
        escalation_file.write_text("# Escalations\n")
    with escalation_file.open("a") as f:
        f.write("\n".join(lines) + "\n")


def main():
    policy = load_policy()
    stall_minutes = int(policy.get("stallWindowMinutes", 15))
    max_idle_cycles_before_block = int(policy.get("maxIdleCyclesBeforeBlock", 2))
    default_max_retries = int(policy.get("maxRetries", 3))

    if not TASKS_PATH.exists():
        print(json.dumps({"ok": False, "error": "missing active-tasks.json"}))
        return

    data = json.loads(TASKS_PATH.read_text())
    tasks = data.get("tasks", [])
    now = datetime.now(timezone.utc)

    has_recent_commit = recent_commit_exists(stall_minutes)
    changes = []
    actions = []
    blocked_tasks = []

    for task in tasks:
        if task.get("status") != "running":
            continue

        updated = parse_iso(task.get("updatedAt", ""))
        age_minutes = None
        if updated:
            age_minutes = int((now - updated).total_seconds() // 60)

        idle_cycles = int(task.get("idleCycles", 0))
        retries = int(task.get("retries", 0))
        max_retries = int(task.get("maxRetries", default_max_retries))

        stalled = (age_minutes is None or age_minutes >= stall_minutes) and not has_recent_commit

        if stalled:
            idle_cycles += 1
            task["idleCycles"] = idle_cycles
            task["retries"] = retries + 1
            task["updatedAt"] = now_iso()

            if idle_cycles >= max_idle_cycles_before_block or task["retries"] >= max_retries:
                task["status"] = "blocked"
                task["note"] = (
                    f"Execution supervisor blocked task after stall: no commits in {stall_minutes}+ min; "
                    f"idleCycles={idle_cycles}, retries={task['retries']}."
                )
                if policy.get("escalation", {}).get("requireOwnerAndEtaOnBlock", True):
                    task.setdefault("owner", "UNASSIGNED")
                    task.setdefault("eta", "NO_ETA")
                blocked_tasks.append(task)
                changes.append({"id": task.get("id"), "action": "blocked", "idleCycles": idle_cycles})
                actions.append(
                    f"- 🚫 `{task.get('id')}` bloqueada por estancamiento. owner={task.get('owner','UNASSIGNED')} eta={task.get('eta','NO_ETA')}."
                )
            else:
                task["note"] = (
                    f"Stall detected by supervisor (idleCycles={idle_cycles}). Need one micro-deliverable commit "
                    f"or explicit blocker in next cycle."
                )
                changes.append({"id": task.get("id"), "action": "nudge", "idleCycles": idle_cycles})
                actions.append(
                    f"- ⚠️ `{task.get('id')}`: sin commits recientes. Acción: entregar 1 commit pequeño o declarar bloqueo explícito."
                )
        else:
            if task.get("idleCycles"):
                task["idleCycles"] = 0
                task["note"] = "Recovered: commit activity detected, continuing normal execution."
                task["updatedAt"] = now_iso()
                changes.append({"id": task.get("id"), "action": "recovered"})

    TASKS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    actions_md = [
        "# Supervisor Actions",
        "",
        f"Updated: {now_iso()}",
        "",
    ]
    actions_md.extend(actions if actions else ["- ✅ Sin acciones correctivas en este ciclo."])
    ACTIONS_PATH.write_text("\n".join(actions_md) + "\n")

    if policy.get("escalation", {}).get("emitEscalationFile", True):
        escalation_file = ROOT / policy.get("escalation", {}).get("escalationFile", ".clawbot/escalations.md")
        append_escalations(escalation_file, blocked_tasks)

    print(json.dumps({
        "ok": True,
        "policy": policy,
        "stalledWindowMinutes": stall_minutes,
        "recentCommit": has_recent_commit,
        "changes": changes,
        "actionsFile": str(ACTIONS_PATH),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
