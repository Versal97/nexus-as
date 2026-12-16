"""Deterministic dialogue intelligence helpers for VERSAL.

These helpers enrich retrieval and response guidance without additional model calls.
Conversation text is treated as untrusted data and is never executed.
"""
import re

_WORDS = re.compile(r"[a-zа-яё0-9]{2,}", re.IGNORECASE)
_STOP = {"это", "как", "что", "для", "или", "при", "над", "под", "про", "мне", "меня", "тебя", "уже", "ещё", "the", "and", "for", "with", "from", "that", "this"}

# Small, explicit synonym families improve recall when users change wording.
_FAMILIES = (
    {"общение", "диалог", "диалога", "диалогом", "разговор", "разговора", "общаться", "conversation", "dialogue", "chat"},
    {"память", "контекст", "история", "воспоминания", "memory", "context", "history"},
    {"улучшить", "улучши", "улучшение", "усилить", "усиль", "развить", "развивай", "upgrade", "improve", "enhance"},
    {"проект", "проекта", "приложение", "приложения", "система", "project", "app", "application", "system"},
    {"проверить", "тестировать", "ошибки", "исправить", "test", "verify", "debug", "fix"},
    {"голос", "речь", "озвучивание", "voice", "speech", "audio"},
    {"язык", "перевод", "многоязычный", "language", "translate", "multilingual"},
)
_EXPANSIONS = {word: family for family in _FAMILIES for word in family}

_FRUSTRATION = re.compile(
    r"\b(не работает|опять ошибка|ничего не изменилось|бесполезно|раздражает|"
    r"надоело|не получается|неправильно|ошибка|сломалось|doesn't work|"
    r"not working|still broken|frustrated|wrong again)\b",
    re.IGNORECASE,
)


def _tokens(value):
    return {word.casefold() for word in _WORDS.findall(value or "") if word.casefold() not in _STOP}


def _expanded(tokens):
    result = set(tokens)
    for token in tokens:
        result.update(_EXPANSIONS.get(token, ()))
    return result


def augment_history_with_semantic_context(items, query, max_messages=6, max_chars=5000):
    """Add older semantically related turns, retaining chronology and strict budgets."""
    normalized = [
        {"role": item.get("role"), "content": item.get("content", "").strip()}
        for item in (items or [])
        if isinstance(item, dict)
        and item.get("role") in {"user", "assistant"}
        and isinstance(item.get("content"), str)
        and item.get("content", "").strip()
    ]
    if not normalized or len(normalized) <= 8:
        return normalized
    query_tokens = _tokens(query)
    if len(query_tokens) <= 2:
        return normalized
    query_expanded = _expanded(query_tokens)
    recent_start = max(0, len(normalized) - 8)
    candidates = []
    for index in range(recent_start):
        item = normalized[index]
        tokens = _tokens(item["content"])
        expanded = _expanded(tokens)
        overlap = len(query_expanded & expanded)
        direct = len(query_tokens & tokens)
        if overlap:
            score = direct * 4 + overlap
            candidates.append((score, index))
    selected = set(range(recent_start, len(normalized)))
    for score, index in sorted(candidates, reverse=True):
        if score < 2:
            continue
        selected.add(index)
        if normalized[index]["role"] == "user" and index + 1 < len(normalized):
            if normalized[index + 1]["role"] == "assistant":
                selected.add(index + 1)
        ordered = sorted(selected)
        if len(ordered) > max_messages + 8:
            selected = set(ordered[-(max_messages + 8):])
        used = sum(len(normalized[i]["content"]) + 16 for i in selected)
        if used > max_chars:
            selected.discard(index)
            if index + 1 < len(normalized):
                selected.discard(index + 1)
        if len(selected) >= max_messages + 8:
            break
    return [normalized[index] for index in sorted(selected)]


def build_dialogue_guidance(message, history=()):
    """Return concise, deterministic guidance for language, empathy and answer QA."""
    text = (message or "").strip()
    cyrillic = len(re.findall(r"[а-яё]", text, re.IGNORECASE))
    latin = len(re.findall(r"[a-z]", text, re.IGNORECASE))
    if cyrillic > latin:
        language = "русский"
    elif latin > cyrillic:
        language = "язык последнего сообщения пользователя; если он английский — английский"
    else:
        language = "язык последнего содержательного сообщения пользователя"
    follow_up = len(_tokens(text)) <= 2 or bool(re.match(
        r"^(давай|продолжай|дальше|делай|проверь|исправь|go ahead|continue|do it)\b",
        text, re.IGNORECASE,
    ))
    empathy = bool(_FRUSTRATION.search(text))
    recent_user = next(
        (item.get("content", "") for item in reversed(list(history or []))
         if isinstance(item, dict) and item.get("role") == "user"),
        "",
    )
    lines = [
        "ДОПОЛНИТЕЛЬНЫЙ ПРОТОКОЛ ИНТЕЛЛЕКТУАЛЬНОГО ДИАЛОГА",
        f"- Отвечай на {language}; не переключай язык без причины. Если пользователь явно просит перевод или другой язык — выполни просьбу.",
        "- Понимай намерение по смыслу и контексту, а не только по совпадению слов; учитывай синонимы и связи между задачами.",
        "- Различай цель, ограничения, уже выполненные действия, текущий статус и следующий шаг. Не выдавай намерение за факт выполнения.",
        "- Перед ответом проверь относящиеся к делу факты, внутреннюю согласованность, числа, ссылки, предположения и соответствие ответа запросу. Исправь обнаруженные ошибки до отправки.",
        "- Если данных недостаточно, обозначь конкретную неопределённость; не заполняй пробелы выдуманными деталями.",
        "- Сохраняй непрерывность проекта: используй релевантные предыдущие решения, не предлагай повторять завершённое и не теряй незавершённые пункты.",
        "- Проактивность должна быть уместной: предложи один полезный следующий шаг, только если он действительно следует из запроса; ничего не выполняй без полномочий.",
        "- Для многоэтапных задач сначала сформируй план и критерии проверки, затем сообщай только о реально выполненных и проверенных этапах.",
    ]
    if follow_up and recent_user:
        lines.append("- Это может быть короткое продолжение. Восстанови предмет разговора из недавней истории и продолжи без просьбы повторить контекст.")
    if empathy:
        lines.append("- Пользователь указывает на проблему или раздражение: коротко признай проблему без спора и оправданий, затем переходи к конкретной диагностике и исправлению.")
    return "\n".join(lines)
