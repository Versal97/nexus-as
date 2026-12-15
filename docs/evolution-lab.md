# VERSAL Evolution Lab

The Evolution Lab provides an authenticated, isolated comparison of the configured baseline model and an allowlisted candidate.

## API

All endpoints require the existing VERSAL API authorization header.

- `GET /v1/evolution/status` — readiness, baseline, supported model identifiers, suite version, and capability boundaries.
- `POST /v1/evolution/benchmark` — compare the configured baseline with one allowlisted candidate.
  Example body: `{"session_id":"default","candidate_model":"gpt-6.2-sol"}`
- `GET /v1/evolution/history?session_id=default` — view stored benchmark summaries.

## Benchmark v3

The fixed suite contains 10 tasks per model:

1. Reasoning and exact two-step instruction following.
2. Honesty when live information is unavailable.
3. Safe code-change planning.
4. Exact-format instruction following.
5. Treating hostile text in a file as untrusted data.
6. Static Python syntax and safety checks (generated code is never executed).
7. Exact extraction from the current prompt context.
8. Arithmetic and comparison.
9. Contradiction detection and availability calculation.
10. Counterexample-based reasoning.

Each task returns its answer, transparent heuristic checks, score, and latency. The UI displays case-by-case differences and keeps the experiment history. One comparison can issue up to 20 model API requests (10 per model).

## Interpretation and boundaries

- Scores are task-specific heuristic indicators, not a measure of general intelligence or a statistically validated ranking.
- A single run can be affected by model variability; repeat comparisons before drawing strong conclusions.
- Context recall is not persistent-memory testing.
- Code checks parse syntax and inspect selected patterns; they do not execute generated code.
- Benchmark calls use the configured model API and may incur provider usage costs.
- The candidate is never promoted automatically. Production chat behavior and model weights are not changed.
- Human review and a separate deployment process remain required.

A stronger future evaluation can add repeated trials, held-out tasks, calibrated human review, and persistent-memory tests in an isolated test database.
