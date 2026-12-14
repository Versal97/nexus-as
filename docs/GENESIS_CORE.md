# VERSAL GENESIS CORE

## Purpose

GENESIS CORE is an auditable architecture planner for the VERSAL AI project. It
turns a goal into a set of bounded workstreams and verification gates. It is
intentionally a proposal engine, not an autonomous production operator.

## API

- `GET /v1/genesis/status` reports the implemented planner surface.
- `POST /v1/genesis/plan` accepts a task, optional objectives and constraints,
  and a risk level (`low`, `normal`, `high`, `critical`).

The current planner uses transparent keyword signals to select workstreams.
It does not call an LLM or external provider. Its output must not be presented
as semantic discovery, proof of correctness, or completed engineering work.

## Workstreams

Reasoning and verification, knowledge and research, long-term context and memory,
multi-agent coordination, controlled self-evolution, simulation, engineering,
and safety governance.

## Adoption gates

1. Define a measurable problem and baseline.
2. Review evidence, assumptions, alternatives, and risks.
3. Run experiments in isolation.
4. Independently verify tests and regression behavior.
5. Obtain explicit human approval before adoption.

High- and critical-risk plans receive an additional risk review before
independent verification.

## Non-goals and safety

GENESIS CORE does not train model weights, execute generated code, make external
changes, merge pull requests, deploy services, or grant itself permissions.
A plan is a plan. Runtime capability must be established separately by tests
and deployment evidence.
