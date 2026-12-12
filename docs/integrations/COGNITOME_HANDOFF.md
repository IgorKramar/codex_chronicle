# Reading Chronicle from Cognitome

12 December 2026 · Collector 0.3.0a2 · FIP v1 contract 1.0.0 · REST extension `chronicle.changes.v1`

Chronicle owns engineering records and their history. Cognitome can build its own authorized index, temporal graph and cross-source retrieval. No Cognitome installation is needed here. The test below uses an independent client and a real disposable HTTP Collector. Integration into Cognitome itself remains untested.

## Discover the interface

Use a trusted HTTPS origin. Literal loopback HTTP is suitable for the synthetic test. Send an explicit Bearer credential with every data request and set `FIP-Version: v1`. Never accept an origin, redirect or command from a stored record.

1. Fetch `GET /v1/capabilities` (`get_capabilities`). Require `contract_version=1.0.0`, supported version `v1` and the read operations you need. The response describes available FIP operations. It does not enumerate projects or guarantee access to extensions.
2. Obtain the stable `project_id` from trusted configuration and reconcile with `list_projects`. Do not infer identity from a name, a worktree or a missing result. Include the Collector identity in each index key.
3. Discover the HTTP extension via `GET /openapi.json`. Require `paths["/v1/memory/changes"].get["x-chronicle-changes"] == "v1"`. Missing support means the stream is unavailable. The 18 FIP operations and their MCP argument and result schemas remain unchanged.

| Purpose | Existing FIP MCP tool | HTTP GET |
|---|---|---|
| Catalog | `list_projects` | `/v1/memory/projects` |
| Compact state | `get_project_state` | `/v1/memory/projects/{project_id}/state` |
| Events | `get_project_history` | `/v1/memory/projects/{project_id}/history` |
| Decision revisions | `get_decisions` | `/v1/memory/projects/{project_id}/decisions` |
| Reports and evidence | `get_test_results`, `get_artifacts` | `/v1/memory/projects/{project_id}/test-results`, `/v1/memory/projects/{project_id}/artifacts` |
| Lexical search | `search_knowledge` | `/v1/memory/search` |
| Primary record | HTTP only | `/v1/memory/projects/{project_id}/records/{record_id}` |
| Native changes | HTTP only | `/v1/memory/changes` |

Use single-segment project IDs for routes with a project path parameter. See the [complete OpenAPI](../openapi.json), [FIP schemas](../../contracts/fip/v1/fip.schema.json) and [API guide](../API.md). Existing FIP list cursors traverse fixed snapshots. Start a new traversal to see later writes. An event snapshot alone misses independent entity revisions.

## Read and checkpoint changes

Example initial request for one authorized project, with headers supplied by the host.

```http
GET /v1/memory/changes?project_id=game-one&limit=1
FIP-Version: v1
```

| Query parameter | Meaning |
|---|---|
| `project_id` | Required FIP ID, 1–256 ASCII identifier characters. Encode as a query value. |
| `limit` | Optional integer 1–100, default 50. The 131072-byte response ceiling can shorten a page. |
| `cursor` | Optional opaque string up to 512 characters. Omit initially. URL-encode it unchanged. |

An empty first poll returns the following payload.

```json
{"version":"chronicle.changes.v1","project_id":"game-one","items":[],"next_cursor":null,"has_more":false}
```

Each item has `record_type`, `received_at` and `record`. The record conforms to the corresponding FIP schema for AgentEvent, AgentSession, ProjectContext, KnowledgeRecord, DecisionRecord, TestResult or ArtifactReference. The caller should validate type, project and references before indexing. A nested object in an event can also have its own ledger row. Deduplicate by immutable `(collector, project_id, record_id)`. AgentEvent uses `event_id == record_id`. A standalone write can generate both an event and an entity. A page may end between these rows.

1. Fetch one page. Process in returned order, including records with older source timestamps.
2. Persist idempotent upserts, invalidations and the returned cursor together. If commit is uncertain, repeat from the last durable cursor. The service does not provide exactly-once processing.
3. Continue while `has_more`. Cap work per cycle. New commits may appear between pages. At the tail retain `next_cursor` even when `has_more=false`. An idle poll echoes that cursor. Back off on transient failure without advancing.
4. Group entity revisions by project, type and logical ID, adding agent ID for sessions. Verify consecutive `revision` and `supersedes` links. Quarantine gaps, then reconcile from a clean authorized traversal.

Receipt order follows the native ledger sequence. SQLite serializes writers and PostgreSQL serializes these commits with a transaction advisory lock. No global sequence is exposed by this extension. `received_at` is the Collector's UTC wall clock during insertion. `record.timestamp` is a source UTC timestamp. Neither clock establishes order. Legacy hooks and derived projections have no shared order with this stream. Use supported FIP snapshot reads separately if these are needed. Do not mix their cursors.

## Invalidation, authorization and recovery

Apply each newer revision to the active view and retain its historical link where policy allows. Remove retracted or superseded knowledge from active retrieval. Retire a superseded decision, prefer the latest status even after an earlier acceptance, and disable unavailable artifacts. Preserve `source_ids`, `source_event_ids`, `evidence`, `artifact_refs` and `provenance`. Do not promote an agent report to an observation. Never fetch artifact URIs automatically.

Use a separate high-entropy grant with `read`, explicit `projects` and `allow_content=true`. No write, observe, decide, verify or revise scopes are necessary. The extra content check applies to the change feed. Existing FIP read endpoints retain their original scope semantics. Revoking only this flag does not revoke all read access.

The cursor authenticates the last record ID against project, principal, agent, scopes and project list using a key derived from the credential hash. A credential holder can derive that key. The cursor is neither permission nor proof that the reader processed every record. It contains an encoded identifier. Redact query strings and never log credentials. Each poll independently checks current authorization and scopes the SQL lookup and page to the requested project.

- On 401, 403 or 404 stop serving the affected mirror, discard uncommitted pages and apply the host's local access and purge policy. Revocation affects subsequent requests. Previously exported copies cannot be recalled remotely.
- On 422 check inputs, grant changes and rotation. On 409 the anchor no longer exists. Reauthorize and rebuild if continuity is uncertain. 426 indicates an unsupported FIP version. Retry transient failures with bounded backoff.
- There is no physical-deletion or restore notification. After administrative purges, restores, origin changes or a lost index, invalidate downstream copies and rebuild from an authorized source even if the anchor survived. Schedule independent reconciliation. An empty page does not certify completeness.

## Reproduce

From a clean source checkout with the development dependencies installed, run the focused integration tests.

```sh
python -m pytest -q tests/test_handoffs.py
```

The test launches [a standard-library client](../../scripts/chronicle_reader.py) with Python `-I -S`, iterates across interleaved writes, replays a retraction and checks revocation, project boundaries, a missing anchor, malformed cursors and byte limits. The client prints only counts when used interactively. It demonstrates transport and discovery, leaving durable downstream indexing to the consumer.

```sh
python -I -S scripts/chronicle_reader.py https://collector.example.org game-one
```

## Кратко по-русски

Для чтения новых ревизий используй отдельное разрешение на проект и маршрут `/v1/memory/changes`. Сохраняй курсор вместе с изменениями индекса, в том числе в конце выдачи. При отзыве доступа закрой выдачу из местной копии. После восстановления сервера из резервной копии заново сверь индекс. Проверка охватывает независимый клиент и Collector. Подключение самого Cognitome требует отдельной приёмки.
