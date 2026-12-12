# ADR 0007 • Bounded context as a read projection

2026-12-12 · Implemented in the preview · links_to [ADR 0004](0004-fip-agent-memory.md), [retrieval](../retrieval.md)

Chronicle has two ledgers and an existing ordered search API. An agent choosing among incidental references needs a compact set of attributable records. In a synthetic test with one primary answer per query and five incidental mentions, source order placed the primary answer first for two of twelve queries.

Keep FIP v1 search, cursors and revisions unchanged. Offer a deterministic, project-scoped lexical projection to the local CLI and to trusted code holding a MemoryService and a fresh authenticated grant. Use only explicit status, authorship, evidence IDs, revision links and lexical matches. No remote model calls, index maintenance or additional writes. Overlapping paths and competing accepted choices warrant inspection. They do not establish authorship, reserve files or adjudicate conflicts.

An inverted index such as SQLite FTS5 could lower read cost on larger collections but introduces rebuild, retention and PostgreSQL parity work. Graph traversal can improve citation recall but needs cycle limits, authorization per hop and quality labels. Semantic retrieval adds model lifecycle and data transfer risks. Measure these options against representative queries and project sizes before adoption. Retain the current search for exhaustive review, pagination and historical queries. The preview bounds its output, not its full-project read cost.

Rollback removes the CLI registration and projection. Stored data, grants, wire formats and ordering stay intact.
