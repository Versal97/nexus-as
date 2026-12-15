# VERSAL Knowledge Auditor

Authenticated endpoints:

- `POST /v1/knowledge/items/{item_id}/audit` — re-checks a saved research item using fresh web search.
- `GET /v1/knowledge/audits` — lists separate audit reports for a session, optionally filtered by item.

Verdicts: `supported`, `partly_supported`, `contradicted`, `outdated`, and `insufficient_evidence`.

Audits are stored separately. They do not edit the original research item, approved memories, or model weights. A human must decide whether to keep, correct, or reject the original item. Reports are model-generated evidence assessments, not guarantees of truth; inspect sources before acting.
