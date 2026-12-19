"""Safe, actionable diagnostics for external model-provider failures."""
import re


def provider_error_detail(exc):
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None) or getattr(exc, "type", None)
    name = type(exc).__name__
    normalized_code = str(code or "").strip().lower()
    if normalized_code in {"credit_balance_exhausted", "insufficient_quota", "billing_hard_limit_reached"}:
        return (
            "У API-провайдера закончился баланс или исчерпана доступная квота. "
            "Пополнение баланса/изменение тарифа требуется в аккаунте провайдера; "
            "VERSAL не может выполнить это автоматически. Проверь биллинг и лимиты проекта."
        )
    if status == 401 or name == "AuthenticationError":
        return "Провайдер отклонил авторизацию (401). Проверь OPENAI_API_KEY в настройках Render."
    if status == 403 or name == "PermissionDeniedError":
        return "Провайдер запретил запрос (403). Проверь доступ проекта к выбранной модели."
    if status == 404 or name == "NotFoundError":
        return "Модель или endpoint не найдены (404). Проверь NEXUS_MODEL и доступность модели для API-аккаунта."
    if status == 429 or name == "RateLimitError":
        return "Превышен лимит или недостаточно средств/квоты у провайдера (429). Проверь лимиты и биллинг."
    if status and status >= 500:
        return f"Временная ошибка провайдера (HTTP {status}). Повтори запрос позже."
    if name in {"APITimeoutError", "Timeout"}:
        return "Истекло время ожидания ответа модели. Повтори запрос."
    if name in {"APIConnectionError", "ConnectError"}:
        return "Сервер VERSAL не смог соединиться с провайдером модели."
    raw = str(exc)[:240]
    raw = re.sub(r"sk-[A-Za-z0-9_-]{8,}", "[скрытый ключ]", raw)
    raw = re.sub(r"Bearer\s+\S+", "Bearer [скрыто]", raw, flags=re.I)
    suffix = f" Код: {code}." if code else ""
    return f"Ошибка провайдера ({name}).{suffix} {raw}".strip()
