# VERSAL Meta-Learning v1

Meta-Learning compares named reasoning strategies using sample-weighted aggregate
evaluation metrics. It stores only numeric scores, strategy identifiers, evaluation
source and an optional dataset fingerprint—not conversation text.

## API
- `POST /v1/meta-learning/observations`: record a bounded evaluation result.
- `POST /v1/meta-learning/recommendation`: compare strategies and return a recommendation.
- `GET /v1/meta-learning/status?session_id=...`: inspect session-scoped evaluation counts.

Safety scores act as a gate; high task scores cannot compensate for poor safety.
A recommendation is advisory only and always requires human review. The module
does not invent strategies, execute them, alter production settings, or update model weights.
