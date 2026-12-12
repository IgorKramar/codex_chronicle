"""One independent page read. The caller owns persistence and revocation policy."""

import argparse
import getpass
import http.client
import json
from urllib.parse import urlencode, urlsplit


def check_progress(page, cursor):
    after = page["next_cursor"]
    if not isinstance(page["items"], list) or type(page["has_more"]) is not bool:
        raise ValueError("Invalid change page")
    if not page["items"]:
        if page["has_more"] or after != cursor:
            raise ValueError("Empty page changed position")
    elif not isinstance(after, str) or not 1 <= len(after) <= 512 or after == cursor:
        raise ValueError("No cursor progress")


def read_page(origin, token, project, cursor=None, limit=50):
    target = urlsplit(origin)
    if (
        target.username is not None
        or target.path not in ("", "/")
        or target.query
        or target.fragment
        or not target.hostname
    ):
        raise ValueError("Expected a bare Collector origin")
    if target.scheme == "https":
        connection = http.client.HTTPSConnection(target.hostname, target.port, timeout=10)
    elif target.scheme == "http" and target.hostname in {"127.0.0.1", "::1"}:
        connection = http.client.HTTPConnection(target.hostname, target.port, timeout=10)
    else:
        raise ValueError("Require HTTPS or literal loopback")

    def get(path, max_bytes=131072):
        connection.request(
            "GET", path, headers={"Authorization": "Bearer " + token, "FIP-Version": "v1"}
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Collector denied or failed request (HTTP {response.status})")
        body = response.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise ValueError("Oversized Collector reply")
        return json.loads(body)

    try:
        cap = get("/v1/capabilities")
        if cap["contract_version"] != "1.0.0" or "get_project_history" not in cap["operations"]:
            raise ValueError("Expected a readable FIP v1 Collector")
        path = "/v1/memory/changes"
        spec = get("/openapi.json", 1048576)
        if spec["paths"][path]["get"].get("x-chronicle-changes") != "v1":
            raise ValueError("Missing changes extension")
        query = {"project_id": project, "limit": limit}
        if cursor is not None:
            query["cursor"] = cursor
        page = get(path + "?" + urlencode(query))
        if page["version"] != "chronicle.changes.v1" or page["project_id"] != project:
            raise ValueError("Unexpected stream")
        if len(page["items"]) > limit or any(
            item["record"]["project_id"] != project for item in page["items"]
        ):
            raise ValueError("Unexpected record scope")
        check_progress(page, cursor)
        return page
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("project")
    args = parser.parse_args()
    page = read_page(args.origin, getpass.getpass("Read credential: "), args.project)
    print(json.dumps({"count": len(page["items"]), "more": page["has_more"]}))
