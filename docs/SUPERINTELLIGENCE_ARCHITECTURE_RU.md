# VERSAL Superintelligence Architecture v1

This release adds an authenticated orchestration and assessment layer at
`/v1/superintelligence` for the fourteen cognitive directions.

## Endpoints

- `GET /v1/superintelligence/status` — capability inventory, implementation states and limitations.
- `POST /v1/superintelligence/assess` — structured assessment of an objective, evidence, assumptions, causal edges, alternatives and stakes.
- `GET /v1/superintelligence/arena` — deterministic architecture smoke checks.

All routes require the existing VERSAL authentication dependency.

## Capability status meanings

- `integrated`: an existing subsystem is connected to the architecture.
- `implemented_v1`: a bounded, testable first implementation is present.
- `partial`: a related subsystem exists, but the complete proposed capability is not implemented.
- `planned`: no complete implementation is claimed yet.

The API intentionally distinguishes implemented foundations from aspirational capabilities.
A causal graph is a supplied hypothesis structure, not proof of causation. Scenario
comparison organizes user-provided risks and benefits; it does not predict outcomes.
Evidence overlap is a lexical signal only, not a truth score.

## Fourteen directions covered

1. Meta-Reasoning 2.0
2. Causal Intelligence
3. World Model
4. Counterfactual Intelligence
5. Neuro-Symbolic Reasoning
6. HyperMemory
7. Continual Learning
8. Meta-Learning
9. Autonomous Discovery
10. Distributed Intelligence
11. Strategic Intelligence
12. Multimodal Intelligence
13. Self-Model
14. Intelligence Arena

## Safety and current limitations

The assessment endpoint is read-only. It does not execute code, call external tools,
write memory, train weights, or mutate production. High- and critical-stakes requests
are escalated to human review. The Cognitive Council currently makes multiple passes
with the same configured model/provider; it is not a collection of independent models.
The LoRA trainer remains a separately invoked CUDA workflow and needs a curated dataset.
No claim of human-like consciousness or general superintelligence is made.

## Verification

Run the repository backend test suite. The focused tests are in
`backend/tests/test_superintelligence.py`.

## Формальная логика v1

Дополнительный endpoint `POST /v1/superintelligence/logic/evaluate` проверяет
ограниченные высказывательные формулы: NOT, AND, OR, IMPLIES и IFF, скобки и
логические константы. Используется полный перебор таблицы истинности максимум
для 12 переменных; выдача полной таблицы ограничена 8 переменными. Это строгая
проверка пропозициональной логики, а не универсальный математический доказатель.

## Стратегическое планирование v1

Endpoint `POST /v1/superintelligence/plan` принимает цель и до 50 этапов с
длительностью, зависимостями, приоритетом и оценками риска. Движок проверяет
ссылки и циклы зависимостей, строит топологический порядок, раннее расписание,
критический путь и суммарную оценку риска. Это планировщик, не исполнитель:
он не запускает действия и не резервирует ресурсы.
