# VERSAL Cognitive Horizons 18–37

Version 1.2.0 adds a persisted, session-scoped seven-stage workflow tracker on top of the Cognitive Horizons planner and its existing research, knowledge approval, Mind Forge, evaluation, and release-gate APIs.

## Endpoints

- `GET /v1/horizons/status`: authenticated inventory of horizons 18–37.
- `POST /v1/horizons/plan`: authenticated deterministic plan selection from an objective, context, constraints, evidence and risk level.
- `POST /v1/horizons/workflows`: create a persisted seven-stage workflow and its initial plan.
- `GET /v1/horizons/workflows`: list workflows in a session.
- `GET /v1/horizons/workflows/{workflow_id}`: retrieve workflow state and verified checkpoints.
- `POST /v1/horizons/workflows/{workflow_id}/checkpoint`: advance exactly one stage after verifying the referenced artifact in the existing Knowledge, Mind Forge or Evolution Lab database.

## Horizons

18 adaptive problem framing; 19 uncertainty topology; 20 hypothesis compiler; 21 adversarial countermodel; 22 evidence provenance; 23 causal intervention; 24 cross-domain transfer; 25 representation search; 26 constraint duality; 27 multi-horizon planning; 28 resource rationality; 29 value of information; 30 robustness envelope; 31 compositional reasoning; 32 knowledge conflict resolution; 33 temporal consistency; 34 human-value alignment; 35 capability-gap discovery; 36 experiment portfolio; 37 verified evolution gate.

## Handoff workflow

1. Build a plan with `/v1/horizons/plan`.
2. Start a research request with `/v1/knowledge/research` only when explicitly requested; it returns a pending knowledge item.
3. Approve or reject that item with `/v1/knowledge/items/{item_id}/decision`.
4. Submit approved IDs to `/v1/mind-forge/from-knowledge`; synthesis creates a pending proposal.
5. Review the proposal through Mind Forge critique and decision endpoints.
6. Evaluate a candidate through the Evolution Lab council and benchmark endpoints.
7. Use the evolution proposal decision endpoint only with CI/regression evidence and explicit human approval.

## Safety and scope

This release is an auditable capability catalog and deterministic planner, not a claim of superintelligence, consciousness, verified novelty, autonomous research or model self-training. It makes no provider calls, memory writes, code execution, external actions, or production changes. Plans are proposals. The workflow tracker persists progress and verifies actual database artifacts from existing services. It does not silently invoke research providers, Mind Forge, or Evolution Lab: those operations remain explicit actions in their respective modules. Checkpoints 2–6 require real persisted records and enforce the approval/critique/experiment evidence sequence. Checkpoint 7 records a human decision only; even `human_approved_candidate` is only a recorded human decision; it does not authorize or perform a release, deployment, or production mutation. The workflow is scoped by `session_id`. Research and synthesis require explicit requests; only approved research records can be passed to Mind Forge. Candidate proposals remain pending until human review. Evaluation endpoints must be explicitly invoked with test material. Any production adoption requires independent tests and explicit human approval.

The status endpoint distinguishes route availability from actual orchestration: `automatic_cross_module_execution` is false. This avoids presenting co-registration in one API as completed autonomous integration.

The iPhone panel reads the same `nexus_token` and `nexus_server` browser-storage keys as the main chat, with guarded storage access.

Keyword matching is intentionally transparent and may miss semantic relevance. Evidence supplied to the planner is counted but not fact-checked.
