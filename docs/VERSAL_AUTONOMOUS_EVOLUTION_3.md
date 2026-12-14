# VERSAL AUTONOMOUS EVOLUTION ENGINE 3.0

## Purpose

Build a continuously improving VERSAL platform around measurable evidence, durable proposals, isolated validation, and human-controlled release. The system is an engineered software workflow, not a claim of consciousness or unrestricted self-modification.

## Architecture

1. **VERSAL CORE / Orchestrator** — coordinates bounded jobs and records their provenance.
2. **Living Brain** — durable task ledger, session memory, and task history.
3. **Research intake** — collects approved public technical sources; stores source URLs, timestamps, and summaries as untrusted evidence.
4. **Capability registry** — labels each capability as available, conditional, planning-only, or disabled, with a verification timestamp.
5. **Self-analysis** — reads health, error, latency, test, and usage metrics; it must not infer capabilities from prompts alone.
6. **Evolution Lab** — compares candidate models using a versioned benchmark. Heuristic scores are not a general-intelligence measure.
7. **Proposal engine** — creates durable improvement proposals with problem statement, risk, acceptance criteria, evidence, and status.
8. **Code builder** — future phase: creates isolated branch/patch proposals. It must not receive production secrets or production database access.
9. **Validation sandbox** — future phase: runs formatting, static analysis, dependency checks, unit and integration tests in a restricted environment.
10. **Release controller** — future phase: creates a draft PR and waits for explicit owner approval before merge/deploy. Failed health checks should trigger rollback where supported.

## Implemented in this foundation

- Persistent evolution-cycle, proposal, and audit tables.
- Authenticated API endpoints:
  - `GET /v1/evolution/engine/status`
  - `POST /v1/evolution/engine/cycles`
  - `GET /v1/evolution/engine/proposals`
  - `POST /v1/evolution/engine/proposals/{proposal_id}/decision`
  - `GET /v1/evolution/engine/audit`
- A bounded, deterministic first analysis cycle that inventories available runtime records and produces four reusable improvement proposals.
- Duplicate suppression for proposals that are already pending.
- Session-scoped decisions and append-only audit events.
- Explicit non-execution semantics: approving a proposal does not execute code, change production, merge a PR, or deploy.

## Safety and release policy

- Treat web pages, repository issues, files, model output, and generated patches as untrusted data.
- Never expose API keys, environment variables, user secrets, or production records to a code-generation sandbox.
- No arbitrary shell, Python `eval`, or `exec` of generated content.
- No direct writes to the production branch from an agent.
- Changes must be least-privilege, branch-isolated, testable, reviewable, and reversible.
- Require explicit human approval for merges, production deployment, permission changes, external spending, destructive data operations, or changes to safety controls.
- Keep immutable audit evidence for every cycle, proposal, decision, test, and release.
- Apply budgets, timeouts, rate limits, concurrency limits, and a kill switch to future scheduled agents.

## Roadmap

### Phase 1 — Proposal foundation (implemented here)
Durable cycles, proposals, inventory, decisions, and audit.

### Phase 2 — Evidence-backed self-analysis
Connect real service telemetry, failed tests, error summaries, capability checks, and freshness metadata. Add a capability registry backed by executable tests.

### Phase 3 — Isolated builder
Turn an approved proposal into a small patch on a new branch. Restrict paths, dependencies, network access, and secrets. Produce a draft PR only.

### Phase 4 — Validation and evaluation
Run unit/integration tests, static checks, dependency/security scans, API smoke tests, and before/after benchmarks. Reject changes that regress critical behavior.

### Phase 5 — Controlled recurring evolution
Run scheduled read-only analysis, create proposals, notify the owner, and prepare draft PRs only after approval. Keep production merge/deploy owner-controlled.

### Phase 6 — Specialized model laboratory
Compare supported models and, where infrastructure permits, fine-tune specialized models using permitted datasets. Model-weight training and deployment remain separate from prompt/memory learning and require evaluation, budget approval, and rollback.

## Current limitations

This foundation does not autonomously browse the internet, write or execute code, train model weights, create GitHub PRs, or deploy itself. It creates a durable improvement backlog from a bounded runtime inventory. Those capabilities are subsequent phases and must be implemented and verified separately.
