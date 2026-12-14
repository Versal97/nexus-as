# VERSAL SELF-EVOLUTION 2.0

This release extends the existing VERSAL self-learning foundation with a scheduled, constrained code-review proposal workflow.

## How it works

- GitHub Actions runs weekly on Monday at 08:00 UTC, or can be started manually.
- The VERSAL code agent reviews the current codebase and proposes one focused improvement.
- Generated changes are restricted to backend application code, backend tests, and web application files.
- Automated checks run before a draft pull request is opened.
- No generated change is merged or deployed automatically. A person reviews and merges every proposal.

## Required repository configuration

- Secret: `OPENAI_API_KEY`
- Variable: `VERSAL_CODE_MODEL`

## Important limits

This is controlled software evolution, not autonomous model-weight training. It does not silently rewrite production code, change workflow/security/deployment files, or bypass human review.


## Next architecture horizon

See [COSMIC_INTELLIGENCE.md](COSMIC_INTELLIGENCE.md) for the proposed multi-layer architecture, evidence standards, measurable evaluation dimensions, autonomous improvement loop, safety boundaries, and phased implementation plan. This blueprint is a roadmap; it does not claim that planned layers are already implemented.
