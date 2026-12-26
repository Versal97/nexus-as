# VERSAL Cognitive Evolution Architecture (Ω-CEA)

Status: design specification for the isolated OMEGA feature branch. This document does not claim that any capability is fully operational merely because a module or route exists.

## Mission

Unify ten cognitive research directions behind one evidence-aware coordinator. Improve measurable task performance, reliability, transfer, and safe reuse of experience. This is not a claim of AGI, consciousness, or superhuman intelligence.

## Ten capability domains and implementation contracts

| Domain | Contract | Evidence required before marking available |
|---|---|---|
| NeuroGenesis | Propose alternative reasoning strategies and select among them on held-out tasks | Reproducible paired tests; strategy provenance; no regression |
| MetaMind | Diagnose failure modes and critique intermediate conclusions | Case-level diagnosis validated against independently labelled failures |
| Knowledge Singularity | Maintain claims, sources, provenance, timestamps, and contradictions | Retrieval, freshness, conflict-resolution and provenance tests |
| Cognitive Parliament | Independent specialist critiques with evidence-weighted synthesis | Ablation against single-agent baseline; disagreement and calibration reports |
| WorldForge | Compare explicit counterfactual scenarios and predicted outcomes | Prediction calibration on held-out outcomes; assumptions exposed |
| Axiom Engine | Propose candidate rules/models from observations | Formal or empirical falsification tests; no unsupported discovery claims |
| Experience Compiler | Convert successful trajectories into versioned, scoped skills | Replay tests, contamination checks, expiry/update semantics |
| Sensorium | Align text, image, audio, video and spatial observations | Modality-specific grounding and cross-modal consistency tests |
| Discovery Engine | Generate hypotheses and bounded experiment proposals | Reproducible protocol, independent holdouts, evidence ledger |
| Intelligence Genome | Version the capability graph, dependencies, limits, and measured gaps | Live route/module audit plus end-to-end capability tests |

## Shared architecture

1. **Perception and task framing** — classify intent, domain, constraints, stakes, and available modalities.
2. **Evidence and memory** — retrieve scoped memories and source-backed claims; preserve provenance and uncertainty.
3. **Strategy generation** — propose multiple candidate approaches; do not treat generated proposals as facts.
4. **Deliberation** — run independent critics and explicitly record unresolved disagreement.
5. **Simulation and experimentation** — use isolated, bounded test environments and held-out datasets.
6. **Evaluation** — compare with a frozen baseline across quality, safety, latency, compute, and transfer.
7. **Experience compilation** — create versioned skill proposals from reproducible successes only.
8. **Governance** — require explicit human approval for code, policy, model, or production changes.
9. **Observability** — record run IDs, dataset fingerprints, model/config versions, evidence references, and failure cases.
10. **Capability genome** — expose actual status as available, partial, conditional, or planned, with evidence and known gaps.

## Cross-cutting invariants

- No paid-provider requirement for deterministic architecture audits or local tests.
- No automatic model-weight updates, model promotion, merge, or deployment.
- No arbitrary execution of generated code or untrusted research content.
- No self-evaluation presented as independent proof.
- No capability is marked available based only on a module name or registered route.
- All learning claims require a frozen baseline, independent holdout, reproducible runs, and regression/safety checks.
- Memory is scoped, provenance-bearing, updateable, and subject to user control.
- Multimodal capability is conditional on actual provider/device availability and explicit permissions.

## Release gates

**Gate A — architecture integrity:** schema validation, route registration, authorization, isolation, provenance, and deterministic unit tests.

**Gate B — capability evidence:** per-domain benchmark, baseline comparison, held-out tests, robustness and failure analysis.

**Gate C — transfer and retention:** demonstrate improvement on fresh tasks and verify that stored skills do not cause regressions or contamination.

**Gate D — human review:** independent blind review where subjective quality is involved; safety review; explicit owner approval.

**Gate E — release:** separate approval for merge and deployment. Passing CI alone never authorizes release.

## Current OMEGA branch mapping

The existing OMEGA branch already contains parts of deliberation, evidence ledger, transfer evaluation, algorithm comparison, research-cycle proposals, calibration, reproducibility, and response benchmarks. Those components are foundations, not proof that all ten domains are complete. The next implementation work must extend and test the existing modules rather than create duplicate subsystems.

Initial known gaps to track:
- independent multi-agent ablation and disagreement calibration;
- counterfactual world-model prediction benchmarks;
- multimodal grounding tests across synchronized modalities;
- skill replay, expiry, and contamination tests;
- explicit capability-genome coverage for all ten domains;
- blind human evaluation of open-ended response quality.

## Reporting rule

Every status report must separate: implemented code, registered API surface, locally passing tests, CI evidence, independent evaluation, and production deployment. Never collapse these into a single “done” claim.
