# VERSAL Advanced Intelligence

## First foundation release: domain map

This module establishes the first structured layer for the seven selected fields:

1. Future discoveries
2. Robotics
3. Programming
4. Economics and finance
5. Engineering and technology
6. Artificial intelligence
7. Brain and intelligence

It provides a stable domain catalog, topic lists, cross-domain relationships, learning paths, and an evidence policy.

## Authenticated API

All endpoints use the existing VERSAL API authorization dependency:

- `GET /v1/intelligence/status` — current implementation scope and explicit capability boundaries.
- `GET /v1/intelligence/domains` — list all seven domains.
- `GET /v1/intelligence/domains/{domain_id}` — details for one domain.
- `GET /v1/intelligence/paths` — cross-domain learning paths.
- `GET /v1/intelligence/paths?domain_id=robotics` — paths that include a selected domain.
- `GET /v1/intelligence/evidence-policy` — source and evidence requirements.

## Evidence discipline

A domain catalog is not a knowledge corpus. Topics and learning routes are a taxonomy, not claims that VERSAL has mastered those subjects. Future research ingestion must retain source provenance, publication dates, uncertainty, and distinctions between facts, interpretations, and hypotheses.

Preferred evidence includes primary research, official technical documentation, standards, and reproducible datasets. Source count alone is not a quality guarantee.

## Deliberate limitations

This release does not crawl the web, ingest books, store verified research, fine-tune models, or change production behavior. It does not claim autonomous learning. Those capabilities require separate source connectors, persistence design, review workflows, evaluations, and explicit human approval.

## Next stages

1. Connect the existing research workflow to domain-tagged research tasks.
2. Store source-backed knowledge with provenance, versioning, and review status.
3. Link concepts across domains and detect stale or conflicting claims.
4. Evaluate retrieval quality with held-out questions and human review.
5. Propose improvements to specialized skills only after evidence-backed tests.


## Domain-aware research integration

The research endpoint accepts an optional `domain_id` from the seven-domain catalog. When supplied, the selected domain's description, topics, and learning objectives guide the research prompt without restricting cross-domain findings. Unknown domain IDs are rejected.

Research records retain their domain tag. Existing databases are migrated additively by adding a nullable `domain_id` column, so older records remain readable and unclassified. The knowledge list endpoint supports an optional `domain_id` filter.

Example request:

```json
{
  "session_id": "your-session",
  "question": "Исследуй современные методы обучения робототехнике",
  "domain_id": "robotics"
}
```

A research result remains pending review and is not added to session memory until the existing explicit approval action is used. Domain tagging is classification and retrieval support, not proof of correctness or model training.
