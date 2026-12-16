# VERSAL Meta-Observer 1.1

## Purpose
A reusable, authenticated audit service for VERSAL modules that need a deterministic second-pass review of answer presentation and process signals.

## API
- `GET /v1/meta-observer/status` reports the observer's capabilities and limits.
- `POST /v1/meta-observer/audit` accepts a task, one to three answer texts, and a risk level (`low`, `normal`, `high`, `critical`).

## Signals
The service reuses the same observer logic as Omni-Intelligence. It reports answer length, explicit uncertainty language, source-language presence, missing/failed answers, and risk-based human-review requirements.

## Limits and privacy
This is deterministic heuristic analysis, not a second AI model or a fact checker. It does not browse or validate sources, retain answer text, call model providers, write memory, execute code, or change production. High- and critical-risk requests are flagged for human review.
