"""Incremental, project-scoped reading of the native FIP ledger, outside the FIP tool set."""

import base64
import hashlib
import hmac
import json
import re

from fastapi import Depends, Query, Request
from fastapi.responses import JSONResponse

from .auth import principal_id
from .fip_store import ENTITY_FIELDS
from .memory_service import ApiFault

MAX_BYTES = 131072
MAX_ITEMS = 100
PROJECT = r"^[A-Za-z0-9_.:@/-]{1,256}$"
CHANGE = {
    "type": "object",
    "required": ["record_type", "received_at", "record"],
    "additionalProperties": False,
    "properties": {
        "record_type": {"enum": list(ENTITY_FIELDS)},
        "received_at": {"type": "string", "format": "date-time"},
        "record": {"oneOf": [{"$ref": "#/components/schemas/" + name} for name in ENTITY_FIELDS]},
    },
}
PAGE = {
    "type": "object",
    "required": ["version", "project_id", "items", "next_cursor", "has_more"],
    "additionalProperties": False,
    "properties": {
        "version": {"const": "chronicle.changes.v1"},
        "project_id": {"type": "string", "pattern": PROJECT},
        "items": {"type": "array", "items": CHANGE, "maxItems": MAX_ITEMS},
        "next_cursor": {"type": ["string", "null"], "maxLength": 512},
        "has_more": {"type": "boolean"},
    },
}


def _cursor(grant, project, anchor):
    # No global sequence in the token. Bind to the actual grant as well as the project.
    context = json.dumps(
        [
            "chronicle.changes.v1",
            project,
            principal_id(grant),
            grant.get("agent_id"),
            sorted(grant["projects"]),
            sorted(grant["scopes"]),
            anchor,
        ],
        separators=(",", ":"),
    ).encode()
    mac = hmac.new(bytes.fromhex(grant["sha256"]), context, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac + anchor.encode()).decode()


def _anchor(cursor, grant, project):
    try:
        if not cursor.isascii() or not 1 <= len(cursor) <= 512:
            raise ValueError
        record_id = base64.urlsafe_b64decode(cursor)[32:].decode("ascii")
        if (
            not 1 <= len(record_id) <= 256
            or "\x00" in record_id
            or not hmac.compare_digest(cursor, _cursor(grant, project, record_id))
        ):
            raise ValueError
        return record_id
    except ValueError:
        raise ApiFault("invalid_cursor", "Cursor does not match this stream") from None


def read_page(store, grant, project, cursor, limit):
    if "read" not in grant["scopes"] or grant.get("allow_content") is not True:
        raise ApiFault("forbidden", "Read scope and explicit content access required", 403)
    if project not in grant["projects"] and "*" not in grant["projects"]:
        raise ApiFault("not_found", "Project not found", 404)
    if not re.fullmatch(PROJECT, project) or not 1 <= limit <= MAX_ITEMS:
        raise ApiFault("invalid_request", "Invalid project or limit")
    items: list[dict] = []
    more = False
    remaining = MAX_BYTES - 1024  # reserve page envelope, project ID and cursor
    with store.connect() as conn:
        after = 0
        if cursor is not None:
            anchor = _anchor(cursor, grant, project)
            row = store.sql(
                conn,
                "SELECT seq FROM fip_records WHERE project_id=? AND record_id=?",
                (project, anchor),
            ).fetchone()
            if row is None:
                raise ApiFault("cursor_expired", "Rebuild the project mirror", 409)
            after = row["seq"]
        rows = store.sql(
            conn,
            """SELECT kind, received_at, body FROM fip_records
               WHERE project_id=? AND seq>? ORDER BY seq LIMIT ?""",
            (project, after, limit + 1),
        )
        for row in rows:
            if len(items) == limit:
                more = True
                break
            record = json.loads(row["body"])
            if record["project_id"] != project:
                raise ApiFault("ledger_mismatch", "Invalid project binding", 500)
            item = {"record_type": row["kind"], "received_at": row["received_at"], "record": record}
            remaining -= len(JSONResponse(item).body) + 1
            if remaining < 0:
                if not items:
                    raise ApiFault("response_too_large", "Record exceeds page budget", 413)
                more = True
                break
            items.append(item)
    return {
        "version": "chronicle.changes.v1",
        "project_id": project,
        "items": items,
        "next_cursor": _cursor(grant, project, items[-1]["record"]["record_id"])
        if items
        else cursor,
        "has_more": more,
    }


def attach_changes(app, store, auth):
    responses = {
        status: {
            "description": "FIP ApiError",
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}},
        }
        for status in (401, 403, 404, 409, 413, 422, 426, 500, 503)
    }
    responses[200] = {
        "description": "Native FIP records in receipt order. Keep the last cursor for polling.",
        "content": {"application/json": {"schema": PAGE}},
    }

    @app.get(
        "/v1/memory/changes",
        operation_id="chronicle_changes_v1",
        tags=["Chronicle extensions"],
        responses=responses,
        openapi_extra={"x-chronicle-changes": "v1"},
    )
    def changes(
        request: Request,
        project_id: str = Query(pattern=PROJECT, max_length=256),
        limit: int = Query(50, ge=1, le=MAX_ITEMS),
        cursor: str | None = Query(None, max_length=512),
        grant=Depends(auth),
    ):
        if request.headers.get("FIP-Version", "v1") != "v1":
            raise ApiFault("unsupported_version", "Supported API version: v1", 426)
        params = request.query_params
        if set(params) - {"project_id", "limit", "cursor"} or len(params.multi_items()) != len(
            params
        ):
            raise ApiFault("invalid_request", "Unknown or duplicate parameter")
        return JSONResponse(
            read_page(store, grant, project_id, cursor, limit),
            headers={"Cache-Control": "private, no-store"},
        )
