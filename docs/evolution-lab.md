# VERSAL Evolution Lab

The Evolution Lab adds an isolated, authenticated model-comparison benchmark.

## API

All endpoints require the existing VERSAL API authorization header.

- `GET /v1/evolution/status` — engine readiness, supported model names, and explicit capability boundaries.
- `POST /v1/evolution/benchmark` — compare the configured production baseline with one allowlisted candidate.
  Example body: `{"session_id":"default","candidate_model":"gpt-6.2-sol"}`
- `GET /v1/evolution/history?session_id=default` — view stored benchmark summaries.

## What it does

- Runs a fixed five-case behavior suite against the baseline and candidate model.
- Records transparent heuristic checks and per-case scores in the existing database.
- Keeps experiments isolated from production chat behavior.
- Rejects model names outside the existing application allowlist.

## What it does not do

- It does not fine-tune or alter neural-network weights.
- It does not automatically switch the production model.
- Scores are simple task-specific heuristics, not a measure of general intelligence.
- Benchmark calls use the configured model API and may incur provider usage costs.

A later training adapter can be added when a supported fine-tuning provider, approved training data, budget limits, and evaluation gates are configured. Promotion must remain a separate human-approved operation.
