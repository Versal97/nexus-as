# VERSAL GENESIS 2.0 — Experiment Lab

## What it does

GENESIS Lab persists bounded experiment designs, proposes three reviewable
change strategies (focused, robustness-first, efficiency-focused), and compares
baseline/candidate measurements supplied by a user or CI job.

It is a deterministic comparison and record-keeping layer. It does not create
source-code patches, execute code, call model providers, train weights, or
change production. The supplied evidence summary is not independently verified.

## API

- `GET /v1/genesis/lab/status`: experiment counts and capability boundaries.
- `POST /v1/genesis/lab/experiments`: create a persistent experiment.
- `GET /v1/genesis/lab/experiments?session_id=default&limit=20`: list history.
- `POST /v1/genesis/lab/experiments/{id}/evaluate`: compare baseline and
  candidate values for every preregistered metric.

## Metrics

Each metric has a stable key, direction (`higher` or `lower`), and role:
- `primary`: candidate must meet the configured minimum improvement.
- `guardrail`: candidate must not regress beyond the configured maximum.

At least one primary metric is required. Metric keys must be unique. All
baseline and candidate values must be finite and present. Evaluations are
one-shot; create a new experiment to record a new comparison.

## Decision and safety

A candidate that meets all primary thresholds and guardrails is marked
`candidate_meets_thresholds`, not approved or promoted. Other outcomes are
`candidate_not_validated`. Both require independent review. The API never
automatically merges, deploys, or changes the active model.
