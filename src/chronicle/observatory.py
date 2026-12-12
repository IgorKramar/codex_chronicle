"""Private, read-only browser for a local Chronicle SQLite journal."""

import datetime as dt
import hmac
import json
import secrets
import sqlite3
import tempfile
from contextlib import ExitStack, closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .config import home, load
from .privacy import redact
from .state import build_state

WINDOW = 300
ASSETS = Path(__file__).parent / "assets" / "observatory"
FILES = {
    "/": ("index.html", "text/html"),
    "/ui.js": ("ui.js", "text/javascript"),
    "/ui.css": ("ui.css", "text/css"),
}


def _text(value, limit=800):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    return value if len(value) <= limit else value[:limit] + "…"


def _event(event):
    p = event["payload"]
    report = p.get("report", {}) if event["kind"] == "MemoryReport" else {}
    title = (
        report.get("Task") or p.get("test_runner") or p.get("tool_name") or p.get("branch") or ""
    )
    details = {
        key: _text(p[key])
        for key in (
            "branch",
            "commit",
            "files",
            "test_runner",
            "exit_code",
            "source_idle_seconds",
            "model",
        )
        if key in p
    }
    details.update({k: _text(v) for k, v in report.items() if v})
    return dict(
        id=event["event_id"],
        project=event["project_id"],
        name=_text(event["project"].get("name") or event["project_id"], 100),
        agent=event["agent_id"],
        computer=event["computer_id"],
        session=event["session_id"],
        worktree=event["worktree_id"],
        at=event["occurred_at"],
        kind=event["kind"],
        title=_text(title, 240),
        source=event["evidence"],
        status=p.get("test_status") if p.get("test_runner") else "",
        details=details,
        memory=bool(report),
    )


def _record(kind, r):
    keys = (
        "task",
        "last_activity",
        "revision",
        "supersedes",
        "source_event_ids",
        "category",
        "text",
        "summary",
        "decision_id",
        "knowledge_id",
        "choice",
        "rationale",
        "consequences",
        "test_id",
        "execution_status",
        "exit_code",
        "current_goal",
        "open_questions",
        "constraints",
    )
    return dict(
        id=r["record_id"],
        project=r["project_id"],
        name=r["project_id"],
        agent=r.get("agent_id"),
        computer=None,
        session=r.get("session_id"),
        worktree=None,
        at=r["timestamp"],
        kind=kind,
        title=_text(
            r.get("title") or r.get("name") or r.get("summary") or r.get("current_goal") or "", 240
        ),
        source=r["provenance"],
        status=r["status"],
        memory=kind not in {"AgentEvent", "AgentSession"},
        details={k: _text(r[k]) for k in keys if r.get(k) is not None},
    )


def _fip_sessions(events, clock, stale):
    """Newest receipt first. Latest explicit revision overrides inferred sessions."""
    sessions: dict[tuple, dict] = {}
    for item in events:
        if (
            item["computer"] is not None
            or not item["session"]
            or item["kind"] not in {"AgentSession", "AgentEvent"}
        ):
            continue
        key = (item["project"], item["agent"], item["session"])
        previous = sessions.get(key)
        if previous and previous.get("source"):
            continue
        explicit = item["kind"] == "AgentSession"
        at = item["details"]["last_activity"] if explicit else item["at"]
        when = dt.datetime.fromisoformat(at)
        if previous and not explicit and dt.datetime.fromisoformat(previous["at"]) >= when:
            continue
        status = item["status"] if explicit else "Unknown"
        if status == "Running" and (clock - when).total_seconds() > stale:
            status = "Stale"
        sessions[key] = dict(
            project=item["project"],
            agent=item["agent"],
            session=item["session"],
            at=at,
            computer=None,
            worktree=None,
            status=status,
            source=item["source"] if explicit else None,
        )
    return list(sessions.values())


def snapshot(database, project=None, cfg=None, demo=False):
    """Project scope precedes LIMIT. Never open a writable connection or run setup."""
    clock = dt.datetime.now(dt.UTC)
    result: dict[str, Any] = dict(
        events=[],
        sessions=[],
        system={},
        limited=False,
        demo=demo,
        at=clock.isoformat(),
        scope=project,
        window=WINDOW,
    )
    if database is None:
        return result
    with closing(
        sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
    ) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        conditions, args = [], []
        if project is not None:
            conditions.append("project_id=?")
            args.append(project)
        projects = (cfg or {}).get("projects", {})
        excluded = [k for k, v in projects.items() if v.get("policy") == "exclude"]
        if excluded:
            conditions.append("project_id NOT IN (" + ",".join("?" for _ in excluded) + ")")
            args.extend(excluded)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        grouped: dict[str, list] = {}
        for table in ("events", "fip_records"):
            if (
                table == "fip_records"
                and not db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='fip_records'"
                ).fetchone()
            ):
                continue
            rows = db.execute(
                "SELECT project_id,kind,body,received_at FROM "
                + table
                + where
                + " ORDER BY seq DESC LIMIT ?",
                [*args, WINDOW + 1],
            )
            for index, row in enumerate(rows):
                if index == WINDOW:
                    result["limited"] = True
                    break
                data = json.loads(row["body"])
                if row["project_id"] != data["project_id"]:
                    raise ValueError("Inconsistent project")
                if table == "events":
                    grouped.setdefault(data["project_id"], []).append(data)
                    item = _event(data)
                else:
                    item = _record(row["kind"], data)
                result["events"].append(dict(item, received=row["received_at"]))
        system = result["system"]
        if cfg is not None:
            system.update(
                collector=bool(cfg.get("collector_url")),
                paused=bool(cfg.get("paused")),
                notion=bool(cfg.get("notion_parent")),
            )
            if system["collector"]:
                exported = [
                    k
                    for k, v in projects.items()
                    if v.get("policy") == "export" and project in (None, k)
                ]
                system.update(pending=0, retries=0)
                if exported:
                    counts = db.execute(
                        "SELECT COUNT(*), SUM(attempts>0), MIN(received_at) FROM events WHERE delivered=0 AND project_id IN ("
                        + ",".join("?" for _ in exported)
                        + ")",
                        exported,
                    ).fetchone()
                    system.update(pending=counts[0], retries=counts[1] or 0, oldest=counts[2])
        if project is None:
            for row in db.execute(
                "SELECT key,value FROM meta WHERE key IN ('last_error','connection','publisher_error','notion:last_publish')"
            ):
                meta = json.loads(row["value"])
                system[row["key"]] = {
                    k: meta[k] for k in ("at", "code", "status", "status_code") if k in meta
                }
    result["sessions"].extend(
        _fip_sessions(result["events"], clock, (cfg or {}).get("stale_seconds", 1800))
    )
    for pid, events in grouped.items():
        state = build_state(list(reversed(events)), (cfg or {}).get("stale_seconds", 1800), clock)
        conflicts = {eid for ids in state["decision_conflicts"].values() for eid in ids}
        for item in result["events"]:
            if item["project"] == pid and item["id"] in conflicts:
                item["conflict"] = True
        for session in state["sessions"]:
            source = next(e for e in events if e["event_id"] == session["event_ids"][-1])
            result["sessions"].append(
                dict(
                    project=pid,
                    agent=session["agent_id"],
                    computer=session["computer_id"],
                    session=session["session_id"],
                    at=session["last_activity"],
                    worktree=source["worktree_id"],
                    status="Ended" if session["ended_at"] else session["status"],
                )
            )
    result["events"].sort(key=lambda e: dt.datetime.fromisoformat(e["at"]), reverse=True)
    return redact(result)


def server(read, port=0):
    key = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        timeout = 4

        def log_message(self, *args):
            pass

        def send(self, code, content=b"", mime="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if (
                self.headers.get_all("Host") != [host]
                or self.headers.get("Origin", origin) != origin
            ):
                return self.send(403)
            if self.path in FILES:
                name, mime = FILES[self.path]
                return self.send(200, (ASSETS / name).read_bytes(), mime)
            if self.path != "/snapshot":
                return self.send(404)
            if not hmac.compare_digest(
                self.headers.get("Authorization", "").encode(), ("Bearer " + key).encode()
            ):
                return self.send(403)
            try:
                content = json.dumps(read(), allow_nan=False).encode()
            except (
                OSError,
                sqlite3.Error,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                RecursionError,
                RuntimeError,
            ):
                return self.send(503)
            self.send(200, content, "application/json")

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    host = f"127.0.0.1:{httpd.server_port}"
    origin = "http://" + host
    return httpd, origin + "/#" + key


def serve(demo=False, port=0, project=None, database=None):
    if demo and database is not None:
        raise SystemExit("Use either --demo or --database")
    if database is not None and not database.is_file():
        raise SystemExit("SQLite journal not found")
    with ExitStack() as stack:
        if demo:
            from .observatory_demo import populate

            database = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "demo.db"
            demo_cfg = populate(database)

        def read():
            if demo:
                return snapshot(database, project, demo_cfg, True)
            if database is not None:
                return snapshot(database, project)
            journal = home() / "events.db"
            return snapshot(
                journal if journal.exists() else None, project, load() if journal.exists() else None
            )

        httpd, url = server(read, port)
        stack.enter_context(httpd)
        print("Chronicle Observatory - private link - Ctrl+C to stop", flush=True)
        print(url, flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
