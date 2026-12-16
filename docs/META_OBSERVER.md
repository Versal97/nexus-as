# VERSAL Meta-Observer 1.2

## Purpose
A reusable authenticated audit service integrated into the main VERSAL chat response path. It runs deterministic checks after the model produces an answer and before the normal chat response is stored.

## Main chat integration
- `ChatIn.stakes` accepts `low`, `normal`, `high`, and `critical` risk levels; existing clients default to `normal`.
- The iPhone web app exposes a risk selector in AI settings and remembers the selection locally.
- The Meta-Observer audits the generated answer without another model/provider call.
- High- and critical-risk answers receive a visible human-review warning.
- The optional existing second-pass model review remains separate and evaluates the original generated answer, not the Meta-Observer warning.
- The chat stream may include a compact `meta_observer` event with priority and heuristic flags.

## API
- `GET /v1/meta-observer/status` reports capabilities, integration status, and limits.
- `POST /v1/meta-observer/audit` accepts a task, one to three answer texts, and a risk level (`low`, `normal`, `high`, `critical`).

## Signals
The service reuses the observer logic from Omni-Intelligence. It reports answer length, explicit uncertainty language, source-language presence, missing/failed answers, and risk-based human-review requirements. Chat audits cap the text examined at 12,000 characters and disclose when truncation occurred.

## Limits and privacy
This is deterministic heuristic analysis, not a second AI model or a fact checker. It does not browse or validate sources, call model providers, write memory, execute code, or change production. The observer does not create a separate retained answer copy; normal chat persistence remains governed by the chat service. A source phrase or URL is not proof that a source exists or supports a claim. High- and critical-risk requests are flagged for human review.
