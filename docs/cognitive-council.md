# VERSAL Cognitive Council

The Cognitive Council is an explicit, authenticated, read-only analysis endpoint.

## Endpoints

- `GET /v1/cognitive/council/status` — provider availability and execution limits.
- `POST /v1/cognitive/council` — run analyst, skeptic, verifier, and synthesis passes.

Example request:

```json
{
  "question": "How can this dialogue flow be improved?",
  "context": "Current project constraints and prior decisions",
  "evidence": ["A source excerpt or observed behavior"]
}
```

Each request performs four calls to the configured model. It is not automatically
invoked for every chat message, so ordinary chat latency and cost do not change.
The three perspectives and synthesis are separate prompts to the same configured
model/provider, not independent models. Their agreement is not proof of truth.

The council does not browse the web, write memory, execute code, or perform external
actions. It returns concise findings, risks, unknowns, caveats, and next steps.
Evidence must be supplied by the caller; source verification remains a separate task.
