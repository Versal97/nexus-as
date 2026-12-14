"""Safe, actionable diagnostics for external model-provider failures."""
import re


def provider_error_metadata(exc):
    """Return bounded, non-secret metadata suitable for server logs."""
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None) or getattr(exc, "type", None)
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            code = code or error.get("code") or error.get("type")
    safe_code = None
    if isinstance(code, str):
        safe_code = re.sub(r"[^A-Za-z0-9_.-]", "", code)[:80] or None
    safe_status = status if isinstance(status, int) and 100 <= status <= 599 else None
    return {"error_type": type(exc).__name__[:80], "status": safe_status, "code": safe_code}


def provider_error_detail(exc):
    metadata = provider_error_metadata(exc)
    status = metadata["status"]
    code = metadata["code"]
    name = metadata["error_type"]

    if code == "insufficient_quota":
        return "Квота облачной модели исчерпана. Проверь бюджет и лимиты API-проекта."
    if code == "rate_limit_exceeded" or status == 429 or name == "RateLimitError":
        return "Превышен лимит запросов облачной модели (429). Подожди и повтори запрос."
    if status == 401 or name == "AuthenticationError":
        return "Провайдер отклонил авторизацию (401). Проверь настройки подключения модели в Render."
    if status == 403 or name == "PermissionDeniedError":
        return "Провайдер запретил запрос (403). Проверь доступ проекта к выбранной модели."
    if status == 404 or name == "NotFoundError":
        return "Модель или endpoint не найдены (404). Проверь выбранную модель и доступность API."
    if status == 400:
        return "Провайдер отклонил параметры запроса (400). Проверь модель и поддерживаемые параметры."
    if status == 408 or name in {"APITimeoutError", "Timeout"}:
        return "Истекло время ожидания ответа модели. Повтори запрос."
    if name in {"APIConnectionError", "ConnectError"}:
        return "Сервер VERSAL не смог соединиться с провайдером модели."
    if status and status >= 500:
        return f"Временная ошибка провайдера (HTTP {status}). Повтори запрос позже."
    if status:
        return f"Провайдер вернул ошибку HTTP {status} ({name})."
    suffix = f" Код провайдера: {code}." if code else ""
    return f"Ошибка облачной модели ({name}).{suffix} Проверь настройки модели и серверный журнал."
