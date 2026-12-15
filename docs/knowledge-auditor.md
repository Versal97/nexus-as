# VERSAL Knowledge Auditor

Authenticated endpoints:
- `POST /v1/knowledge/items/{item_id}/audit` re-checks one saved research item with fresh web search.
- `GET /v1/knowledge/audits` lists audit reports for the requested session.

Verdicts: `supported`, `partly_supported`, `contradicted`, `outdated`, and `insufficient_evidence`.

Audits are stored separately. They do not edit the original research item, approved memories, or model weights. A human must decide whether to keep, correct, or reject the original item. Reports are model-generated evidence assessments, not guarantees of truth; inspect cited sources before acting.
