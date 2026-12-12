"""Private, read-only browser for a local Chronicle SQLite journal."""

import datetime as dt
import hmac
import json
import re
import secrets
import sqlite3
import tempfile
from contextlib import ExitStack, closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .config import home, load
from .observatory_history import KINDS, Cursors, InvalidQuery, history_page, validate, where_project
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
            "execution_status",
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
        "runner",
        "event_type",
        "artifact_id",
        "artifact_type",
        "sha256",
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


def _diagnostic(meta):
    """Only coarse status and timestamps, never arbitrary error strings or URLs."""
    safe: dict[str, Any] = {}
    if not isinstance(meta, dict):
        return safe
    code = meta.get("code")
    if isinstance(code, str) and re.fullmatch(r"[a-zA-Z_]{1,60}", code):
        safe["code"] = code
    if meta.get("status") in ("connected", "failed"):
        safe["status"] = meta["status"]
    if type(meta.get("status_code")) is int and 100 <= meta["status_code"] <= 599:
        safe["status_code"] = meta["status_code"]
    at = meta.get("at")
    try:
        if isinstance(at, str):
            stamp = dt.datetime.fromisoformat(at)
            if stamp.tzinfo is not None:
                safe["at"] = stamp.astimezone(dt.UTC).isoformat()
        elif isinstance(at, float | int) and not isinstance(at, bool):
            safe["at"] = dt.datetime.fromtimestamp(at, dt.UTC).isoformat()
    except (OSError, OverflowError, ValueError):
        pass
    return safe


def _project_row(row, grouped=None):
    data = json.loads(row["body"])
    if row["project_id"] != data["project_id"]:
        raise ValueError("Inconsistent project")
    if row["ledger"] == "events":
        if grouped is not None:
            grouped.setdefault(data["project_id"], []).append(data)
        item = _event(data)
    else:
        item = _record(row["kind"], data)
    return dict(item, received=row["received_at"], ledger=row["ledger"])


def snapshot(database, project=None, cfg=None, demo=False, *, history=None, cursors=None):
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
        kinds=KINDS,
        projects=[],
    )
    if database is None:
        if history is not None:
            validate(history, project)
            if history.get("cursor"):
                raise InvalidQuery()
            return dict(events=[], cursor=None, next=None, at=clock.isoformat(), scanned=0)
        return result
    with closing(
        sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
    ) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        projects = (cfg or {}).get("projects", {})
        excluded = [k for k, v in projects.items() if v.get("policy") == "exclude"]
        tables = ["events"]
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='fip_records'"
        ).fetchone():
            tables.append("fip_records")
        if history is not None:
            stat = database.stat()
            return history_page(
                db,
                tables,
                project,
                excluded,
                history,
                cursors,
                (stat.st_dev, stat.st_ino),
                _project_row,
            )

        conditions, args = where_project(project, excluded)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        grouped: dict[str, list] = {}
        for table in tables:
            rows = db.execute(
                f"SELECT project_id,kind,body,received_at,'{table}' AS ledger FROM {table}"
                + where
                + " ORDER BY seq DESC LIMIT ?",
                [*args, WINDOW + 1],
            )
            for index, row in enumerate(rows):
                if index == WINDOW:
                    result["limited"] = True
                    break
                result["events"].append(_project_row(row, grouped))
            result["projects"].extend(
                r[0]
                for r in db.execute(
                    f"SELECT DISTINCT project_id FROM {table}"
                    + where
                    + " ORDER BY project_id LIMIT 501",
                    args,
                )
            )
        result["projects"] = sorted(set(result["projects"]))
        result["project_limit"] = len(result["projects"]) > 500
        result["projects"] = result["projects"][:500]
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
                system[row["key"]] = _diagnostic(meta)
    result["sessions"].extend(
        _fip_sessions(result["events"], clock, (cfg or {}).get("stale_seconds", 1800))
    )
    for pid, events in grouped.items():
        state = build_state(list(reversed(events)), (cfg or {}).get("stale_seconds", 1800), clock)
        conflicts = {eid for ids in state["decision_conflicts"].values() for eid in ids}
        for item in result["events"]:
            if item["ledger"] == "events" and item["project"] == pid and item["id"] in conflicts:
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
    cursors = Cursors()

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
            self.route(False)

        def do_POST(self):
            self.route(True)

        def route(self, history):
            if self.headers.get_all("Host") != [host] or self.headers.get_all(
                "Origin", [origin]
            ) != [origin]:
                return self.send(403)
            if not history and self.path in FILES:
                name, mime = FILES[self.path]
                return self.send(200, (ASSETS / name).read_bytes(), mime)
            if self.path != ("/history" if history else "/snapshot"):
                return self.send(404)
            if len(self.headers.get_all("Authorization", [])) != 1 or not hmac.compare_digest(
                self.headers.get("Authorization", "").encode(), ("Bearer " + key).encode()
            ):
                return self.send(403)
            try:
                if history:
                    size = self.headers.get("Content-Length", "")
                    if (
                        self.headers.get("Transfer-Encoding")
                        or self.headers.get_all("Content-Length") != [size]
                        or not size.isascii()
                        or not size.isdigit()
                        or len(size) > 4
                        or not 1 <= int(size) <= 8192
                        or self.headers.get_content_type() != "application/json"
                    ):
                        return self.send(400)
                    try:
                        params = json.loads(self.rfile.read(int(size)).decode("utf-8"))
                    except (ValueError, RecursionError):
                        return self.send(400)
                    if not isinstance(params, dict):
                        return self.send(400)
                    result = read(history=params, cursors=cursors)
                else:
                    result = read()
                content = json.dumps(result, allow_nan=False).encode()
            except InvalidQuery:
                return self.send(400)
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

        def read(**kwargs):
            if demo:
                return snapshot(database, project, demo_cfg, True, **kwargs)
            if database is not None:
                return snapshot(database, project, **kwargs)
            journal = home() / "events.db"
            return snapshot(
                journal if journal.exists() else None,
                project,
                load() if journal.exists() else None,
                **kwargs,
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
