# VERSAL ABSOLUTE INTELLIGENCE — implemented foundation

This change extends the autonomous learning cycle with a persistent Intelligence
Genome and additional GENESIS planning workstreams. It is an incremental,
testable foundation, not a claim of superintelligence or autonomous model-weight
self-improvement.

## Autonomous reflection

- On first startup, create a daily reflection schedule for the `default` session
  unless `VERSAL_AUTONOMOUS_LEARNING_ENABLED=false`.
- The existing hourly GitHub Actions scheduler calls
  `POST /v1/learning/run-due`; the database interval controls when a session
  becomes eligible.
- At most three recently active sessions are processed per scheduler run.
- Reflection can create deduplicated learning proposals without per-cycle
  approval. Proposal promotion remains an explicit human action.
- Successes and sanitized failures are written to the autonomous cycle ledger.
- An existing explicit pause or custom interval is preserved at startup.

Configuration:
- `VERSAL_AUTONOMOUS_LEARNING_ENABLED`: defaults to `true`.
- `VERSAL_AUTONOMOUS_LEARNING_INTERVAL_HOURS`: 24, 72, or 168; defaults to 24.
- The configured interval limits frequency, not monetary spend. Reflection calls
  the configured model provider and can consume provider quota or incur costs.

## Intelligence Genome

Authenticated endpoints:
- `GET /v1/intelligence-genome/status?session_id=default`
- `POST /v1/intelligence-genome/events`
- `GET /v1/intelligence-genome/events?session_id=default`
- `POST /v1/intelligence-genome/benchmarks`
- `GET /v1/intelligence-genome/benchmarks?session_id=default`

The append-only, session-scoped ledger stores hypotheses, experiments, skills,
failures, discoveries, architecture notes, and benchmark outcomes. Each event
can include evidence, a source reference, confidence, and tags. Content
fingerprints prevent repeated identical events within a session. Different
sessions remain isolated.

Benchmark records retain the suite name, baseline/candidate versions, measured
metrics, stated outcome, evidence summary, and source reference. The API validates
finite metric values and distinct versions, but it does not independently run
the benchmark or verify the submitted evidence. Metric meaning remains defined
by each benchmark suite.

## GENESIS planning expansion

GENESIS now recognizes additional workstreams for:
- Meta-learning strategy research.
- Scientific discovery and falsifiable hypotheses.
- Specialized model research and training feasibility.
- Intelligence Genome and evolution history.
- Benchmark suites and regression measurement.

Planning remains deterministic keyword routing. It does not execute experiments,
train models, invoke providers, or change production.

## Boundaries and not-yet-implemented capabilities

- No foundation-model weights are trained or modified.
- No autonomous code generation/execution or automatic production deployment.
- No independent swarm of separately trained agents is created by this change.
- No world simulator or verified scientific discovery engine is implemented here.
- No budget cap is enforced by this controller; provider costs depend on external
  provider billing and configuration.
- Actual scheduled execution requires the GitHub Actions workflow to be enabled,
  its API URL and authorization secrets configured, and the deployed API reachable.
- New API routes exist in this repository branch. They are not available in
  production until the PR is merged and the API deployment is updated.

The system can autonomously reflect and propose improvements on its schedule,
while keeping promotion and high-impact changes reviewable and human-controlled.
