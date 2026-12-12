"""Generate disposable synthetic records through the normal local store."""

import datetime as dt

from .store import Store

WORK = [
    (
        "Atlas",
        "planner",
        "laptop",
        "Define retry rules for the offline cache",
        "Use exponential backoff",
        14,
    ),
    ("Orbit", "tester", "runner", "Check time zone conversion", "Normalize to UTC on ingest", 36),
    (
        "Atlas",
        "reviewer",
        "studio",
        "Review cache recovery after restart",
        "Retry at fixed intervals",
        91,
    ),
    (
        "Papertrail",
        "writer",
        "laptop",
        "Update the quick start guide",
        "Keep setup steps together",
        212,
    ),
    (
        "Orbit",
        "builder",
        "studio",
        "Migrate the event index",
        "Keep the old index for rollback",
        464,
    ),
    (
        "Papertrail",
        "editor",
        "studio",
        "Check links in published guides",
        "Check external links separately",
        2210,
    ),
]


def populate(database):
    store = Store(database)
    now = dt.datetime.now(dt.UTC)
    events = []
    projects = {}
    for i, (name, agent, machine, task, choice, age) in enumerate(WORK):
        pid = name.lower()
        projects[pid] = {"policy": "local" if pid == "papertrail" else "export"}
        report = dict(
            Task=task,
            Actions=[],
            Changes=[],
            Problems=[],
            Confidence="Review pending",
            Decisions=[
                dict(
                    id="ADR-07" if pid == "atlas" else f"ADR-{i:02}",
                    status="Accepted",
                    problem=task,
                    alternatives=[],
                    choice=choice,
                    rationale="Limit coordination costs",
                    consequences="Review on the next release",
                )
            ],
            Evidence=["Synthetic example"],
            **{"Next Steps": ["Request a second review"]},
        )
        test = dict(
            tool_name="shell",
            test_runner="pytest",
            execution_status="completed",
            test_status="Failed" if i == 1 else "Passed",
            exit_code=int(i == 1),
        )
        actions = [
            ("SessionStart", {"branch": "topic/" + agent}),
            ("PreToolUse", {"tool_name": "shell"}),
            ("PostToolUse", test),
            ("Checkpoint", {"source_idle_seconds": 18}),
            ("MemoryReport", {"report": report}),
        ]
        if i == 1:
            actions[-1], actions[2] = actions[2], actions[-1]
        if i in (3, 4):
            actions.append(("SessionEnd" if i == 3 else "Interrupt", {}))
        for j, (kind, payload) in enumerate(reversed(actions)):
            evidence = {"MemoryReport": "agent_reported", "Checkpoint": "derived"}.get(
                kind, "observed"
            )
            events.append(
                dict(
                    schema_version=1,
                    event_id=f"sample-{i}-{j}",
                    kind=kind,
                    agent_id=agent,
                    computer_id=machine,
                    session_id=f"session-{i + 1:02}",
                    project_id=pid,
                    project={"name": name, "remote": ""},
                    worktree_id="topic/" + agent,
                    turn_id=None,
                    payload=payload,
                    evidence=evidence,
                    occurred_at=(
                        now - dt.timedelta(seconds=age + j**2 * (120 + i * 19))
                    ).isoformat(),
                )
            )
    events.sort(key=lambda e: str(e["occurred_at"]))
    store.append(events[:-2], delivered=True)
    store.append(events[-2:])
    store.retry([events[-1]["event_id"]], now.timestamp() + 60)
    store.set_meta("connection", {"status": "failed", "at": now.isoformat(), "status_code": 503})
    return {"projects": projects, "collector_url": "https://collector.invalid"}
