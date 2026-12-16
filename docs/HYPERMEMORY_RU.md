# VERSAL HyperMemory v1

A separate session-scoped long-term memory layer with typed records, tags, confidence,
importance, provenance, access metadata and bounded retrieval.

## API
- `POST /v1/hypermemory/records` saves an explicitly supplied or approved memory.
- `POST /v1/hypermemory/retrieve` retrieves records for one session.
- `GET /v1/hypermemory/status?session_id=...` reports session-scoped counts.
- `DELETE /v1/hypermemory/records/{id}?session_id=...` archives a record.

All endpoints use existing VERSAL authentication. The chat endpoint adds matching
HyperMemory records to its context while retaining the existing untrusted-memory
instruction rules.

## Retrieval and limits
Ranking combines token overlap, tag overlap, phrase match, importance, confidence
and recency. Results are bounded by count and character budget. This is deterministic
keyword retrieval, not vector search; it does not fact-check or autonomously create
records and it does not train model weights.
