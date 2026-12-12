# 0009 · Traverse local ledgers with bounded cursors

Accepted for the preview. Retain the single loopback viewer. Each ledger has an independent receipt sequence. Capture a high-water mark per visible table in one read transaction. Use inclusive ranges of unseen sequence numbers and merge the two heads. Commit order within each ledger wins over physical clock corrections. There is no cross-ledger causal order.

The server holds only ranges and scope under a random, bounded, in-memory cursor. Each request reapplies exclusions and filters. A new search or refresh starts a new traversal. Expired and mismatched cursors fail closed. Concurrent appends cannot displace an existing page. Deletions during traversal can remove rows. No long-running read transaction, database copy or OFFSET is needed.

The search examines only displayed, sanitized fields, in bounded chunks. A sparse filter can take many requests. The overview keeps its bounded cost and indicates incomplete coverage. This is separate from the [incremental FIP interface](0010-native-change-feed.md).
