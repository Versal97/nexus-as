"""Routing policy for independent Astra review of difficult VERSAL tasks.

The policy is intentionally deterministic and bounded: it decides when a second
model call is worth its latency and cost. It does not claim to measure intelligence.
"""

_ENGINEERING_MARKERS = (
    "код", "программ", "ошиб", "отлад", "архитектур", "разработ",
    "инженер", "алгоритм", "безопас", "тест", "оптимиз", "интеграц",
    "api", "python", "javascript", "typescript", "backend", "frontend",
    "database", "deploy", "github", "render", "нейросет", "модель",
    "обучен", "самообуч", "интеллект", "математ", "рассчит",
    "исследован", "автоматизац", "инфраструктур", "сервер", "проектирован",
    "debug", "refactor", "repository", "deployment", "machine learning",
)

_DEEP_REASONING_MARKERS = (
    "докажи", "доказательств", "гипотез", "теорем", "бесконеч",
    "сверхинтеллект", "самосовершенств", "саморазвити", "сделай умнее",
    "умнее астры", "умнее astra", "лучше астры", "лучше astra", "сделай versal умнее astra", "сравни модел", "сравнение моделей",
    "найди противореч", "проведи аудит", "оцени риски", "исследуй",
    "спроектируй", "разработай стратег", "найди оптимальн",
    "prove ", "proof ", "hypothesis", "theorem", "self-improv",
    "make it smarter", "smarter than astra", "better than astra", "outperform", "benchmark", "compare models",
    "security audit", "architecture review",
)


def astra_review_reasons(
    message: str,
    stakes: str = "normal",
    explicitly_requested: bool = False,
) -> tuple[str, ...]:
    """Return stable reasons for invoking Astra, useful for audit and tests."""
    if explicitly_requested:
        return ("explicit_request",)
    if stakes in {"high", "critical"}:
        return ("high_stakes",)

    normalized = (message or "").casefold()
    reasons: list[str] = []
    if len(normalized) >= 1400:
        reasons.append("long_context")
    if any(marker in normalized for marker in _DEEP_REASONING_MARKERS):
        reasons.append("deep_reasoning")
    engineering_hits = sum(marker in normalized for marker in _ENGINEERING_MARKERS)
    if engineering_hits:
        reasons.append("engineering")
    if engineering_hits >= 2:
        reasons.append("multi_signal_technical")
    return tuple(reasons)


def should_use_astra_review(
    message: str,
    stakes: str = "normal",
    explicitly_requested: bool = False,
) -> bool:
    """Use Astra for explicit, high-stakes, deep-reasoning, or technical requests.

    Short everyday conversation remains single-model to avoid unnecessary cost.
    """
    return bool(astra_review_reasons(message, stakes, explicitly_requested))
