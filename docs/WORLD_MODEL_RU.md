# VERSAL Persistent World Model v1

The authenticated `/v1/world-model` API adds a persistent, session-isolated graph
for explicit entities, directed relations and timestamped observations.

## Endpoints

- `GET /status` — storage counts and capability limits.
- `POST /entities`, `GET /entities?session_id=...` — create/list entities.
- `POST /relations`, `GET /relations?session_id=...` — create/list directed edges.
- `POST /observations`, `GET /observations?session_id=...` — append/list observations.

Every endpoint requires the existing VERSAL authentication dependency. All reads and
writes are scoped by the caller-supplied session ID. Relations and observations may
reference only entities from the same session. Entity properties are JSON-validated
and limited to 8 KB.

Evidence labels distinguish observed, source-supported, hypothetical and assumed
claims. A confidence value records an explicitly supplied estimate; it is not an
automatically calibrated probability.

## Limitations

This is a durable structured knowledge graph, not a live physical-world simulator.
It does not independently verify truth, infer causation, ingest camera/audio streams,
or automatically write to conversational memory. Session IDs are data-isolation
keys within this API and must be generated and managed by the authenticated client.
