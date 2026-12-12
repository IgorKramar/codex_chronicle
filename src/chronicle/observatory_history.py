"""Private, read-only keyset traversal of two independent SQLite journals."""

import datetime as dt
import heapq
import secrets
from collections import OrderedDict
from threading import Lock

from .events import HOOKS
from .fip_store import ENTITY_FIELDS
from .privacy import redact

KINDS = [*HOOKS, "Checkpoint", "MemoryReport", "GitSnapshot", *ENTITY_FIELDS]
PAGE_SIZE = 50
SCAN_LIMIT = 512
FIELDS = {
    "project",
    "kind",
    "query",
    "start",
    "end",
    "order",
    "view",
    "source",
    "session",
    "agent",
    "computer",
    "ledger",
    "cursor",
}


class InvalidQuery(ValueError):
    """Invalid history request or an expired cursor."""


class Cursors:
    """Opaque references keep sequence gaps and other projects' activity private."""

    def __init__(self):
        self.lock = Lock()
        self.entries: OrderedDict[str, tuple] = OrderedDict()

    def save(self, binding, bounds, at):
        key = secrets.token_hex(24)
        with self.lock:
            self.entries[key] = (binding, bounds.copy(), at)
            if len(self.entries) > 256:
                self.entries.popitem(last=False)
        return key

    def load(self, key, binding):
        with self.lock:
            if key not in self.entries or self.entries[key][0] != binding:
                raise InvalidQuery()
            self.entries.move_to_end(key)
            _, bounds, at = self.entries[key]
            return bounds.copy(), at


def validate(params, scope):
    if not isinstance(params, dict) or set(params) - FIELDS:
        raise InvalidQuery()
    if any(not isinstance(v, str) or len(v) > 256 for v in params.values()):
        raise InvalidQuery()
    if (
        (scope is not None and params.get("project", scope) != scope)
        or params.get("kind", "") not in ["", *KINDS]
        or params.get("ledger", "") not in {"", "events", "fip_records"}
        or params.get("source", "") not in {"", "observed", "agent_reported", "derived"}
        or params.get("order", "desc") not in {"asc", "desc"}
        or params.get("view", "all") not in {"all", "memory"}
        or len(params.get("query", "")) > 160
    ):
        raise InvalidQuery()
    try:
        for field in ("start", "end"):
            date = params.get(field)
            if date and dt.date.fromisoformat(date).isoformat() != date:
                raise InvalidQuery()
    except ValueError as exc:
        raise InvalidQuery() from exc
    if params.get("end") and params.get("start", "") > params["end"]:
        raise InvalidQuery()


def _matches(item, params, words):
    if params.get("view") == "memory" and not item["memory"]:
        return False
    if params.get("source") and params["source"] != item["source"]:
        return False
    # In a session drill-down, an explicitly empty identity means null (FIP).
    # Only an absent key can match all agents or machines.
    for field in ("session", "agent", "computer"):
        if field in params and (params[field] or None) != item[field]:
            return False
    if params.get("start") or params.get("end"):
        stamp = dt.datetime.fromisoformat(item["at"]).astimezone(dt.UTC).date().isoformat()
        if stamp < params.get("start", "") or (params.get("end") and stamp > params["end"]):
            return False
    if not words:
        return True
    text = " ".join(
        str(v)
        for v in [*(v for k, v in item.items() if k != "details"), *item["details"].values()]
        if v is not None
    ).casefold()
    return all(word in text for word in words)


def _rows(db, table, conditions, args, lo, hi, descending):
    direction = "DESC" if descending else "ASC"
    terms = [*conditions, "seq BETWEEN ? AND ?"]
    return db.execute(
        f"SELECT seq,project_id,kind,body,received_at,'{table}' AS ledger FROM {table} WHERE "
        + " AND ".join(terms)
        + f" ORDER BY seq {direction} LIMIT ?",
        [*args, lo, hi, SCAN_LIMIT + 1],
    )


def history_page(db, tables, scope, excluded, params, cursors, identity, project_row):
    """Always reapply scope. A cursor stores only remaining inclusive sequence ranges."""
    validate(params, scope)
    project = scope if scope is not None else params.get("project") or None
    conditions, args = where_project(project, excluded)
    filters = tuple(sorted((k, v) for k, v in params.items() if k != "cursor"))
    binding = (identity, scope, tuple(sorted(excluded)), filters)
    cursor = params.get("cursor")
    if cursor:
        bounds, at = cursors.load(cursor, binding)
    else:
        at = dt.datetime.now(dt.UTC).isoformat()
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        bounds = {
            table: (1, db.execute(f"SELECT MAX(seq) FROM {table}" + where, args).fetchone()[0] or 0)
            for table in tables
            if not params.get("ledger") or table == params["ledger"]
        }
        cursor = cursors.save(binding, bounds, at)

    descending = params.get("order", "desc") == "desc"
    words = params.get("query", "").casefold().split()
    # Preserve each ledger's commit order even across wall-clock corrections.
    # Compare only the two stream heads. No OFFSET, full-history sort or open
    # read transaction across HTTP requests.
    rows = heapq.merge(
        *(
            _rows(db, table, conditions, args, lo, hi, descending)
            for table, (lo, hi) in bounds.items()
            if lo <= hi
        ),
        key=lambda r: (r["received_at"], r["ledger"], r["seq"]),
        reverse=descending,
    )
    items: list[dict] = []
    scanned = 0
    following = None
    for row in rows:
        if len(items) == PAGE_SIZE or scanned == SCAN_LIMIT:
            following = cursors.save(binding, bounds, at)
            break
        table = row["ledger"]
        lo, hi = bounds[table]
        bounds[table] = (lo, row["seq"] - 1) if descending else (row["seq"] + 1, hi)
        scanned += 1
        if params.get("kind") and params["kind"] != row["kind"]:
            continue
        item = redact(project_row(row))
        if _matches(item, params, words):
            items.append(item)
    return dict(events=items, cursor=cursor, next=following, at=at, scanned=scanned)


def where_project(project, excluded):
    conditions, args = [], []
    if project is not None:
        conditions.append("project_id=?")
        args.append(project)
    if excluded:
        conditions.append("project_id NOT IN (" + ",".join("?" for _ in excluded) + ")")
        args.extend(excluded)
    return conditions, args
