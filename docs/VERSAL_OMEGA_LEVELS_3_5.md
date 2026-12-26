# VERSAL OMEGA — levels 3–5 integration

This change adds a small, provider-free coordination layer over existing VERSAL
modules. It deliberately does not duplicate agent, memory, reasoning, world-model,
research, learning, or evolution implementations.

## Endpoints

All endpoints require the existing authenticated-user dependency:

- `GET /v1/unified-core/omega/status` — evidence-aware subsystem inventory and governance limits.
- `POST /v1/unified-core/omega/plan` — create a six-stage research/engineering mission plan. It never executes it.
- `POST /v1/unified-core/omega/experiment-gate` — check a submitted experiment against explicit
  improvement, repeatability, evidence, safety, and regression criteria. Passing
  only makes a candidate eligible for human review; it does not promote anything.

## Safety and scope

- No model provider calls and no paid API requirement.
- No automatic code execution, model-weight changes, production changes, or deployment.
- No claim that VERSAL has achieved AGI, consciousness, or superhuman intelligence.
- Subsystem status is intentionally conservative: a source module is evidence of
  implementation presence, not proof of end-to-end operational capability.
- The experiment gate is a deterministic checklist, not a statistical-significance
  test. Evidence references are caller-supplied and are not fetched by this endpoint.

## Verification

Run from the repository root:

```bash
python -m unittest backend.tests.test_omega_intelligence
```

The existing CI suite should also run on the pull request.
