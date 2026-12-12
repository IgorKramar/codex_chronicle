# User and operations guide

[Русский](guide.ru.md) · [Installation](../README.md) · [Interface](observatory.md) · [Integration matrix](compatibility.md)

## First event

Run the README setup first. To stay separate from an existing install, set CHRONICLE_HOME to a new private absolute directory **before** init, and keep it consistent across hook and worker processes. In a disposable checkout, simulate one hook without a paid agent or credentials.

```sh
python -c 'import json,os; print(json.dumps(dict(hook_event_name="Stop",session_id="demo",cwd=os.getcwd())))' | chronicle hook
chronicle agent --once
chronicle projects
chronicle observe
```

Expect a Stop event. It marks a turn boundary. It says nothing about test success. Close the viewer, reopen it and inspect the same source ID. Use `chronicle report --project PROJECT_ID --json` for full local state and [context](retrieval.md) for a bounded handover. Record a deliberate report with `chronicle memory --project PROJECT_ID --session SESSION_ID --file REPORT.json` using [the field list](../plugin/skills/chronicle-memory/SKILL.md).

## Installation and configuration

On Windows use `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1`. Install separately inside WSL. Both paths still need live acceptance. To install a local wheel, substitute its path for the dot in the README. Keep the environment at the same path while hooks are installed. Run `chronicle install --prepare-only` for inspection, then `chronicle install`. Review the generated commands in Codex before granting trust. Confirm a fresh SessionStart appears in the viewer.

Configuration lives in CHRONICLE_HOME (default ~/.chronicle). New projects are local. Use `chronicle projects --project PROJECT_ID --policy exclude` to skip a project or `--policy local` to keep events on the machine. Pause and resume with `chronicle pause` and `chronicle resume`. Mode Minimal skips tool and subagent hooks. Standard is the default. Verbose currently uses Standard capture fields. A worker wakes every second and checks for sync every 60 seconds by default. Local retention applies only to delivered legacy rows. See [privacy](../SECURITY.md).

## Architecture

Hook → atomic spool → worker → SQLite WAL → optional Collector → optional Notion. The Collector stores legacy events and a separate FIP revision ledger in SQLite or PostgreSQL. [Decisions](adr/0006-local-preview.md) describe receipt order, uncertain delivery and local access. No global order spans the ledgers. Always quote source IDs with project and ledger. Times are UTC. A stale session is a lack of recent observations.

## A second computer and Collector

Initialize each computer separately. Check that the canonical Git remote and the project ID agree. For a checkout without a remote, bind a directory to an already registered ID with `chronicle projects --bind DIRECTORY --project PROJECT_ID`. Never clone computer identities. For a fresh server in a private working directory install the server extra from the source checkout. These commands create two credentials. Replace all placeholders and keep the credential files off Git.

```sh
python -m pip install '.[server]'
python scripts/provision.py --auth-file PRIVATE/auth.json --credential-file PRIVATE/writer.env --project PROJECT_ID --computer COMPUTER_ID
python scripts/provision.py --auth-file PRIVATE/auth.json --credential-file PRIVATE/reader.env --project PROJECT_ID --read-only
CHRONICLE_AUTH_FILE=PRIVATE/auth.json CHRONICLE_DATABASE=PRIVATE/collector.db python -m uvicorn chronicle.collector:create_app --factory --host 127.0.0.1 --port 8787 --no-access-log
```

Provision a different writer for each computer. Use a protected HTTPS endpoint and a secret manager to provide CHRONICLE_WRITE_TOKEN to its worker. Configure `chronicle config --collector-url https://collector.example.org`, then explicitly allow the project with `chronicle projects --project PROJECT_ID --policy export`. Past pending events can now leave this machine. Run `chronicle sync` and confirm receipt with the independent reader. Local-only rows are also pending. Use a restricted reader to confirm the other project is invisible. [Deployment files](../deploy/compose.local.yaml) are optional. PostgreSQL uses a protected DSN and a database per trust boundary. Rotate grants by adding a replacement, switching clients, then revoking the old hash.

## REST and MCP

[OpenAPI](openapi.json) covers the 30 HTTP operations. Start with GET /v1/capabilities using a scoped Bearer header. [Examples](../contracts/fip/v1/examples/) include request and response shapes. For HTTP writes send the record body with Idempotency-Key. MCP accepts the wrapper. Keep the same principal, operation, key and body on retries. A 409 requires inspection.

Install `python -m pip install '.[mcp]'`. Configure the host to launch the absolute path to `chronicle` with argument `mcp`, CHRONICLE_API_URL and CHRONICLE_READ_TOKEN. By default tools are read-only. For writes provision a separate FIP grant with --fip, --principal, --agent and --allow-content. Set CHRONICLE_API_TOKEN, CHRONICLE_CLIENT_ID, CHRONICLE_MCP_WRITE_ENABLED=1 and a private CHRONICLE_FIP_OUTBOX per principal. Never share a queue across identities. Inspect a blocked head before `chronicle fip-sync --retry-blocked`. Local pause does not stop independent MCP writers. [Notion](NOTION_SETUP.md) needs its own integration. Collector legacy events can be published when the destination is enabled. FIP projects require an additional allowlist.

## Recovery

Stop incoming hooks, drain the worker, then stop the worker and any MCP writers. Confirm zero spool files with `chronicle status`. Run the following in a private directory with new destination names.

```sh
chronicle backup journal-snapshot
chronicle restore journal-snapshot recovered
CHRONICLE_HOME="$PWD/recovered" chronicle doctor
CHRONICLE_HOME="$PWD/recovered" chronicle status
```

The [SQLite online backup](https://www.sqlite.org/backup.html) includes committed WAL data, pending events, metadata and the default FIP queue if present. Each file has its own snapshot. No cross-file transaction. Hashes detect corruption, not forgery. Protect the entire snapshot and restore only trusted copies. Back up custom outboxes, credentials and quarantined files separately. The restored home is paused, with automatic startup and destinations off. Review bindings before resuming on the same machine. Reconnect a recovered FIP queue only by deliberately selecting recovered-fip-client.db with the original identity. For PostgreSQL use a consistent dump, retain publisher mapping and uncertain-write state, restore to a fresh database and test replay before enabling writers. [Deployment scripts](../scripts/backup.sh) stop the Collector and need a maintenance window.

## Troubleshooting, upgrade and removal

- No events. Check trust, the Python path, CHRONICLE_HOME, pause, exclusions, spool, quarantine and `chronicle doctor`. A fail-open hook can return zero after an error. On integrity failure preserve the original database and sidecars and restore separately.
- Stuck queue. Inspect grant, destination and worker environment. A lost ACK permits replay. Never assume a Notion create failed solely because its response is missing.
- Upgrade. Back up first. Stop workers, install the new wheel in the same environment, reinstall the plugin and recheck trust. Compare source IDs and pending rows. Roll back using the previous wheel and verified snapshot on a separate home. Review [changed session keys](adr/0006-local-preview.md) before publishing.
- Remove. Stop any user-installed worker service or login task. Run `chronicle uninstall` before `python -m pip uninstall codex-chronicle`. Remove only this dedicated environment and the verified Chronicle home after exporting any data needed. Revoke issued grants separately. Remote and backup copies survive removal.
