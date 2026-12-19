"""Bounded policy for requesting an independent Astra review."""

_ENGINEERING_MARKERS = (
    "код", "программ", "ошиб", "отлад", "архитектур", "разработ",
    "инженер", "алгоритм", "безопас", "тест", "оптимиз", "интеграц",
    "api", "python", "javascript", "typescript", "backend", "frontend",
    "database", "deploy", "github", "render", "нейросет", "модель",
    "обучен", "самообуч", "интеллект", "математ", "рассчит",
    "исследован", "автоматизац", "инфраструктур", "сервер", "проектирован",
)


def should_use_astra_review(
    message: str,
    stakes: str = "normal",
    explicitly_requested: bool = False,
) -> bool:
    """Review explicitly, for high-stakes work, or for complex technical tasks.

    This deliberately avoids a second provider call for ordinary short chats.
    """
    if explicitly_requested or stakes in {"high", "critical"}:
        return True

    normalized = (message or "").casefold()
    if len(normalized) >= 1400:
        return True

    return any(marker in normalized for marker in _ENGINEERING_MARKERS)
