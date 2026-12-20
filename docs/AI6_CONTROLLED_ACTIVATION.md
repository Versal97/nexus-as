# VERSAL AI 6 controlled adapter activation

## Purpose

Stage 3 adds a persistent, owner-scoped opt-in gate for the already validated AI6 adapters. It does not activate ordinary-chat routing and does not add model/provider calls, background jobs, code execution, memory writes, external actions, or production mutation.

## Endpoints

All endpoints require the existing authenticated Bearer authorization.

- `GET /v1/cognition/ai6/activation/status` — list validated adapters and the current owner's enabled set.
- `GET /v1/cognition/ai6/activation/audit?limit=50` — read the owner's activation and gate audit events.
- `POST /v1/cognition/ai6/activation/enable` — enable one adapter after exact typed confirmation.
- `POST /v1/cognition/ai6/activation/disable` — disable one adapter after exact typed confirmation (immediate rollback).
- `POST /v1/cognition/ai6/run` — run explicitly supplied typed assessment adapters only when every requested adapter is enabled for the authenticated owner.
- `POST /v1/cognition/ai6/run/memory` — owner-authorized session memory retrieval gate.
- `POST /v1/cognition/ai6/run/context` — owner-authorized session context retrieval gate.

Enable request:

```json
{
  "adapter_id": "collective_role_decomposition",
  "confirmation": "ENABLE collective_role_decomposition",
  "reason": "Owner-approved opt-in"
}
```

Disable request uses `"confirmation": "DISABLE <adapter_id>"`.

The confirmation is exact, is never stored, and is required on each state change. Unknown or unvalidated adapter IDs are rejected. No adapters are enabled by default.

## Ownership and persistence

Activation state and audit events are stored in the application database, scoped to the authenticated user ID (or the service-token principal). One user's activation cannot authorize another user's run. The database is initialized during application startup and works through the existing SQLite/Turso connection abstraction.

## Execution boundaries

The new `/ai6/run*` routes are the controlled activation path. Existing `/ai6/assess` and `/ai6/coordinate` contracts remain available and unchanged for backwards compatibility; they already require explicit authenticated API requests and do not route ordinary chat. Enabling an adapter does not cause it to run automatically in chat.

The activation gate only authorizes the named deterministic adapter call. It does not grant permission to execute a plan, call paid providers, alter source code, write memory, trigger external actions, or deploy production changes. Those remain separate operations with their existing controls.

## Audit and rollback

Successful enable/disable operations, allowed runs, and blocked runs are recorded with owner, adapter, action, actor type, reason where supplied, and timestamp. Disabling an adapter immediately blocks subsequent calls through the controlled `/ai6/run*` routes. Re-enabling requires a new exact confirmation.
