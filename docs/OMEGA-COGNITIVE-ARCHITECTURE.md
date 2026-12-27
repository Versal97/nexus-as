# VERSAL OMEGA Unified Cognitive Architecture

This integration exposes ten research directions through a route-aware architecture inventory and the existing VERSAL AI 6 typed-adapter coordinator.

## API

All three endpoints are authenticated and are part of the existing `/v1/unified-core` router.

- `GET /v1/unified-core/omega/cognitive-architecture/status` — reports route registration and linked AI6 faculty/adapter coverage.
- `POST /v1/unified-core/omega/cognitive-architecture/plan` — builds a bounded, non-executing plan.
- `POST /v1/unified-core/omega/cognitive-architecture/assess` — invokes explicitly supplied typed AI6 adapters and returns deterministic quality synthesis.

## Ten OMEGA layers

| OMEGA layer | Existing AI6 faculty mapping |
| --- | --- |
| Meta-Intelligence Core | metacognition |
| World Model Engine | strategic |
| Abstract Reasoning Engine | neural_reasoning |
| Recursive Intelligence Engine | evolution |
| Universal Knowledge Synthesis | memory |
| Discovery Intelligence | science, creativity |
| Parallel Thought Universe | collective |
| Epistemic Intelligence | metacognition |
| Cognitive Architecture Evolution | evolution, autonomy |
| Unified Multimodal Mind | universal |

The mapping is an integration map, not a claim that every faculty is a fully autonomous general-purpose engine. The status endpoint reports the actual adapter IDs and maturity returned by the AI6 registry.

## Example: plan only

```http
POST /v1/unified-core/omega/cognitive-architecture/plan
Authorization: Bearer <VERSAL_TOKEN>
Content-Type: application/json
```

```json
{
  "objective": "Evaluate a testable improvement to reasoning quality",
  "domain": "research",
  "risk_level": "normal",
  "constraints": ["No paid providers", "No automatic production changes"],
  "available_inputs": ["text"],
  "max_hypotheses": 5
}
```

This returns all ten layers, up to ten proposed workstreams, verification gates, and stop conditions. It does not execute them.

## Example: explicit typed assessment

```http
POST /v1/unified-core/omega/cognitive-architecture/assess
Authorization: Bearer <VERSAL_TOKEN>
Content-Type: application/json
```

```json
{
  "task": "Explore and verify a small reasoning improvement",
  "creativity": {"count": 5, "seed": 41},
  "calculations": {
    "variables": {"x": 2.0},
    "expressions": [{"expression": "x * 3", "expected": 6.0}]
  },
  "review_stakes": "normal"
}
```

The coordinator adds a deterministic perspective-decomposition check if one was not supplied. It invokes only the typed adapters represented in the request; it does not automatically run every possible adapter. Results report invoked adapter IDs and their outcomes.

## Safety and limitations

- These endpoints do not make cloud-provider calls.
- The assessment path uses bounded existing adapters; it does not execute external actions, write memories, run generated code, train model weights, modify production, or deploy.
- The planner's parallel workstreams are proposals, not concurrent agent execution.
- A registered route or adapter is not proof of factual correctness or broad general intelligence.
- Source verification, independent human review, and task-specific tests remain necessary.
- Activation of gated AI6 adapters and all production changes remain separate approval-controlled operations.
