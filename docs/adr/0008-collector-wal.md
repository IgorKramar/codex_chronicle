# 0008 · Bound the lifetime of the SQLite WAL to the ASGI application

Accepted for the preview. Supersedes no protocol.

Closing the last SQLite connection checkpoints the log and typically unlinks it. On a shared disk the latency of this work is visible to an HTTP caller. Reusing an active transaction would pin a snapshot. Relaxing synchronous commits would risk acknowledged events.

Keep an idle handle without a transaction during the ASGI lifespan. Requests still own their connections, FULL commits, rollback and digest checks. The usual WAL autocheckpoint stays enabled. For legacy writes, serialize the same Store's writers after validation to avoid competing busy handlers. SQLite arbitrates between processes, separate instances and the FIP ledger. There is no global fairness guarantee. PostgreSQL retains its two distinct transaction-level advisory locks. Each ledger orders committed receipts independently.

Authorize the sanitized event before writing. If normalization changed the input, validate it again and authorize its final form. Preserve full batch rollback on content conflict. No change to grants, receipt order, indexes, schemas or delivery semantics. Disabling ASGI lifespan loses the idle handle optimization. Use online backup or a clean shutdown, never copy a live main file alone. Long readers can still grow the WAL.

See [measurements](../performance.md) and [tests](../../tests/test_collector.py). To revert, stop the test application gracefully and use the prior build on an offline copy. No migration is required.
