# VERSAL Omni-Intelligence 1.0

## Purpose
A bounded API orchestration layer that queries configured OpenAI, Claude, and Gemini providers in parallel, reports their individual outcomes, compares answer wording, and applies a risk gate.

## API
- `GET /v1/omni-intelligence/status` reports configured providers without exposing credentials.
- `POST /v1/omni-intelligence/run` accepts `task`, optional `providers`, and `stakes` (`low`, `normal`, `high`, `critical`).

## Interpretation
The comparison is lexical and diagnostic only. Agreement is not proof of truth, and similarity does not establish independent verification. The endpoint does not fetch external evidence. One configured provider is reported as a single-provider result, not a council consensus. High- and critical-stakes requests require human review.

## Cost and safety
Each configured provider may incur a separate API charge. Calls are made only when the authenticated endpoint is invoked. The endpoint does not write memory, execute generated code, perform external actions, or modify production state.
