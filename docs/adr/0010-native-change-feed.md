# ADR 0010 · A project-scoped native change feed

Accepted for the 0.3.0a2 preview on 12 December 2026.

## Context

The FIP v1 event history provides snapshot pagination. Independent revisions of knowledge, decisions and artifacts are separate records. Their source clocks can move backwards. Reusing the last snapshot cursor or a timestamp as a polling checkpoint can therefore omit changes. The public FIP contract has closed schemas and existing clients.

## Decision

Add an HTTP-only [changes extension](../integrations/COGNITOME_HANDOFF.md) discovered through OpenAPI. Keep FIP v1 and its 18 operations unchanged. Read from the existing project and sequence index, ordered by committed receipt, and expose an opaque cursor anchored to an immutable record ID. Bind it to the caller and project, and independently authorize each poll for read, content and project access. Avoid disclosing global sequence gaps. Bound page count and encoded size.

## Consequences

The application owns the index and its atomic cursor checkpoint. Repeated pages require idempotent application. A credential holder can derive the cursor binding key, so a cursor cannot attest completeness. Administrative deletion and restoration require explicit reconciliation. Legacy projections remain separate. No new service, storage migration or dependency on an indexer is required. See the [black-box tests](../../tests/test_handoffs.py).
