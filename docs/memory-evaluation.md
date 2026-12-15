# VERSAL Long-Term Memory Evaluation

The authenticated memory evaluation endpoints provide a reversible storage probe:

- `GET /v1/memory-evaluation/status` — reports readiness and run count.
- `POST /v1/memory-evaluation/run` — checks synthetic write/read, session isolation, ordered retrieval, and cleanup.
- `GET /v1/memory-evaluation/history` — lists prior probe results.

The probe creates a unique synthetic session namespace, never selects user memory content, and deletes only rows carrying its own generated session IDs. It reports failure rather than claiming success if an operation raises.

This validates database persistence mechanics and session scoping only. It does not prove semantic recall, truthfulness of stored facts, resistance to stale knowledge, or model learning. Those require a separate controlled benchmark using explicitly supplied test fixtures. No model weights, user memories, production settings, or deployment behavior are changed by the evaluation.
