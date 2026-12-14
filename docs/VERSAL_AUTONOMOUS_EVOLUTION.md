# VERSAL Autonomous Evolution 1.0

## What runs autonomously

On first startup, the controller creates a daily scheduled reflection for the
`default` session when `VERSAL_AUTONOMOUS_LEARNING_ENABLED` is enabled. The
setting defaults to enabled. The existing GitHub Actions workflow
`.github/workflows/self-learning-scheduler.yml` triggers hourly and calls
`POST /v1/learning/run-due`; the database interval ensures a session is only
processed when due.

The existing reflection engine reviews recent conversation history, redacts
common credential/contact patterns, and may create deduplicated learning
proposals. Each scheduled attempt is recorded in a persistent cycle ledger.
Only minimal outcome metadata is stored; transcripts and provider error details
are not copied into the ledger.

## Status endpoint

Authenticated endpoint:

- `GET /v1/autonomy/status?session_id=default`

It reports the actual per-session schedule, cycle counts, recent outcomes, and
the system's autonomy boundaries.

## Configuration

- `VERSAL_AUTONOMOUS_LEARNING_ENABLED`: defaults to `true`. Set to `false`
  to prevent first-startup creation of the automatic default schedule.
- `VERSAL_AUTONOMOUS_LEARNING_INTERVAL_HOURS`: `24`, `72`, or `168`;
  defaults to `24`.

Startup uses `INSERT OR IGNORE`, so an existing explicit pause or custom
schedule is preserved. The existing authenticated learning schedule endpoint
can still pause or change the schedule.

## What this does not do

- It does not train or modify foundation-model weights.
- It does not automatically promote model-generated instructions into active
  behavior. Learning proposals remain reviewable and require explicit approval
  before promotion.
- It does not write code, merge pull requests, deploy services, or change
  production models.
- It does not guarantee a 24/7 worker. Actual scheduled execution requires the
  GitHub Actions workflow to be enabled, its API URL and authorization secrets
  to be configured, and the deployed API to be reachable.
- Reflection uses the configured model provider and may consume provider quota
  or incur costs. The interval bounds frequency; it is not a monetary budget.

The controller is an auditable autonomous research/reflection loop, not a
claim of consciousness or unlimited self-improvement.
