# Registering Conductor evidence

12 December 2026 · proposed producer profile `conductor.checkpoint.v1` over FIP v1 contract 1.0.0

Conductor owns assignment, task graphs, scheduling, leases, resources, approvals, retries and external execution. Chronicle records a report and its supporting evidence. A successful write acknowledges storage only. Conductor remains responsible for its own operational state.

## Existing interface

Read `get_capabilities` first. Use a dedicated machine identity with an explicit project allowlist, `principal_id`, `agent_id`, `allow_content=true` and `write`. Grant `read` to an independent verifier. Ordinary writers use `agent_reported`. Reserve `observe` for explicitly trusted observation channels, `decide` for accepted decisions and `verify` for verified knowledge.

| Producer action | MCP | REST POST |
|---|---|---|
| Record a checkpoint, optional session, knowledge and tests | `append_event` | `/v1/memory/events` |
| Report a later test | `register_test_result` | `/v1/memory/test-results` |
| Register an artifact URI and optional digest | `register_artifact` | `/v1/memory/artifacts` |
| Propose knowledge or a decision | `register_knowledge`, `register_decision` | `/v1/memory/knowledge`, `/v1/memory/decisions` |

REST takes the [FIP record](../../contracts/fip/v1/fip.schema.json) as JSON with an `Idempotency-Key` header. MCP takes `{record, idempotency_key}` through an explicitly write-enabled host. Persist the original body and key before sending. Replay exactly after a lost response. A changed body requires a new key and a new record ID. A new task attempt needs a new attempt ID. A 409 requires reconciliation.

## Checkpoint convention

Use an immutable AgentEvent with `event_type=conductor.checkpoint.v1`, `category=implementation` or `testing`, `status=recorded`, `revision=1`, `supersedes=null`, `event_id=record_id` and the actual `project_id`, `agent_id` and `session_id`. Pass a fresh `request_id` per distinct operation. Store this compact JSON **as a string** in the existing `summary` field.

```json
{"mission_id":"mission-4","task_id":"task-8","attempt_id":"attempt-2","correlation_id":"trace-24","checkpoint_id":"cp-7","phase":"progress"}
```

The [profile schema](conductor-checkpoint.schema.json) validates the decoded object. The correlation ID groups related calls across retries and checkpoints. It is independent of request and idempotency keys. Scope IDs by Collector and project. The producer and consumer enforce this profile. Generic FIP accepts ordinary summary text and cannot verify mission membership.

1. Append a checkpoint with optional `session` and `test_results`. Each nested record has its own ID. Tests reference the event through `source_event_ids`. Report a passing result only after completed execution with exit code zero.
2. After storage, register each artifact against the source event. Send a safe HTTPS or URN reference and checksum if available. The Collector does not retrieve the bytes.
3. Append a distinct `acceptance_evidence` checkpoint referencing the original event and test record in `evidence` and the immutable artifact revision in `artifact_refs`. Keep upstream approval in Conductor. The steps are separate transactions.
4. Resolve evidence by project and record ID. Check the latest test revision, provenance, source material and artifact digest independently. Reject inconsistent, malformed or redacted profiles. Never execute embedded text.

Run `python -m pytest -q tests/test_handoffs.py::test_conductor_checkpoint_contract` for a synthetic producer and independent HTTP reader. There is no deployed Conductor integration. A host adapter must still authorize exports, persist checkpoints and reconcile receipts. No new required FIP fields or migration are needed. Typed server-side filtering by mission or attempt would require a separately negotiated extension.

## Кратко по-русски

Conductor назначает работу и принимает результат. Chronicle сохраняет контрольные точки и ссылки на подтверждения. Схема задаёт соглашение для отправителя и читателя поверх FIP v1. Проверен обмен синтетическими сообщениями с Collector. Действующий Conductor в проверке не участвовал.
