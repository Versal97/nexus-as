# VERSAL Long-Term Memory Evaluation

Authenticated endpoints:

- `GET /v1/memory-evaluation/status` — reports storage readiness and evaluation history count.
- `POST /v1/memory-evaluation/run` — checks synthetic committed write/read, session isolation, retrieval order, and cleanup.
- `GET /v1/memory-evaluation/history` — lists recent diagnostic runs.

The probe uses a random synthetic session namespace. It never selects user memory content and deletes only rows with its own generated session IDs. If cleanup cannot be confirmed, the run is reported as failed.

This validates database persistence mechanics and session scoping only. It does not prove semantic recall, factual accuracy, resistance to stale knowledge, or model learning. It never changes model weights.
