"""Owner-scoped, auditable activation gates for validated VERSAL AI 6 adapters.

Activation only authorizes explicit calls through /ai6/run* endpoints. It never
turns on ordinary-chat routing, provider calls, code execution, or production actions.
"""
from fastapi import HTTPException

from .db import connect
from .versal_ai6 import ai6_status


def validated_adapter_ids() -> list[str]:
    status = ai6_status()
    implemented = set(status["canonical_adapter_coverage"]["adapter_ids"])
    declared_contract_tests = set(
        status["canonical_rollout"]["stages"][2]["declared_contract_test_ids"]
    )
    return sorted(implemented & declared_contract_tests)


def init_ai6_activation_db() -> None:
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS ai6_adapter_activation (
                owner_id TEXT NOT NULL,
                adapter_id TEXT NOT NULL,
                enabled INTEGER NOT NULL CHECK(enabled IN (0, 1)),
                activated_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(owner_id, adapter_id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS ai6_activation_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id TEXT NOT NULL,
                adapter_id TEXT NOT NULL,
                action TEXT NOT NULL,
                actor_type TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS ai6_activation_audit_owner_id "
            "ON ai6_activation_audit(owner_id, id)"
        )


def _owner_id(principal: dict) -> str:
    if not isinstance(principal, dict):
        raise HTTPException(403, "Недопустимый субъект авторизации.")
    if principal.get("type") == "user":
        user_id = principal.get("user_id")
        if not isinstance(user_id, str) or not user_id:
            raise HTTPException(403, "Не удалось определить владельца аккаунта.")
        return "user:" + user_id
    if principal.get("type") == "service":
        return "service"
    raise HTTPException(403, "Недопустимый субъект авторизации.")


def _actor_type(principal: dict) -> str:
    return str(principal.get("type", "unknown"))[:32]


def _audit(db, owner_id: str, adapter_id: str, action: str,
           actor_type: str, reason: str = "") -> None:
    db.execute(
        "INSERT INTO ai6_activation_audit "
        "(owner_id, adapter_id, action, actor_type, reason) VALUES (?, ?, ?, ?, ?)",
        (owner_id, adapter_id, action, actor_type, reason[:300]),
    )


def activation_status(principal: dict) -> dict:
    init_ai6_activation_db()
    owner_id = _owner_id(principal)
    with connect() as db:
        rows = db.execute(
            "SELECT adapter_id, enabled, activated_at, updated_at "
            "FROM ai6_adapter_activation WHERE owner_id=? ORDER BY adapter_id",
            (owner_id,),
        ).fetchall()
        audit_count = db.execute(
            "SELECT COUNT(*) AS n FROM ai6_activation_audit WHERE owner_id=?",
            (owner_id,),
        ).fetchone()["n"]
    stored = {row["adapter_id"]: dict(row) for row in rows}
    adapters = []
    for adapter_id in validated_adapter_ids():
        record = stored.get(adapter_id, {})
        adapters.append({
            "adapter_id": adapter_id,
            "validated": False,
            "activation_eligible": True,
            "validation_basis": "declared_contract_test_allowlist_not_ci_attestation",
            "enabled": bool(record.get("enabled", 0)),
            "activated_at": record.get("activated_at"),
            "updated_at": record.get("updated_at"),
        })
    enabled = [item["adapter_id"] for item in adapters if item["enabled"]]
    return {
        "engine": "VERSAL AI 6 CONTROLLED ACTIVATION",
        "version": "1.0.0",
        "scope": "authenticated_owner",
        "enabled_adapter_ids": enabled,
        "enabled_count": len(enabled),
        "validated_adapter_count": len(adapters),
        "contract_test_adapter_count": len(adapters),
        "validation_basis": "declared_contract_test_allowlist; CI success is tracked separately and is not inferred by this runtime endpoint",
        "adapters": adapters,
        "audit_event_count": audit_count,
        "automatic_chat_routing": False,
        "provider_calls": 0,
        "external_actions": False,
        "code_execution": False,
        "production_changes": False,
        "notice": "Активация разрешает только явные вызовы через /ai6/run*; обычный чат не запускает адаптеры автоматически.",
    }


def set_adapter_activation(principal: dict, adapter_id: str, enabled: bool,
                           confirmation: str, reason: str = "") -> dict:
    init_ai6_activation_db()
    owner_id = _owner_id(principal)
    allowed = set(validated_adapter_ids())
    if adapter_id not in allowed:
        raise HTTPException(422, "Адаптер отсутствует в проверенном реестре AI6.")
    expected = ("ENABLE " if enabled else "DISABLE ") + adapter_id
    if confirmation != expected:
        raise HTTPException(422, "Точное подтверждение операции не совпадает.")
    action = "enabled" if enabled else "disabled"
    with connect() as db:
        db.execute(
            "INSERT INTO ai6_adapter_activation "
            "(owner_id, adapter_id, enabled, activated_at, updated_at) "
            "VALUES (?, ?, ?, CASE WHEN ?=1 THEN CURRENT_TIMESTAMP ELSE NULL END, CURRENT_TIMESTAMP) "
            "ON CONFLICT(owner_id, adapter_id) DO UPDATE SET "
            "enabled=excluded.enabled, "
            "activated_at=CASE WHEN excluded.enabled=1 THEN CURRENT_TIMESTAMP "
            "ELSE ai6_adapter_activation.activated_at END, "
            "updated_at=CURRENT_TIMESTAMP",
            (owner_id, adapter_id, 1 if enabled else 0, 1 if enabled else 0),
        )
        _audit(db, owner_id, adapter_id, action, _actor_type(principal), reason)
    return {
        "updated": True,
        "adapter_id": adapter_id,
        "enabled": enabled,
        "owner_scope": owner_id,
        "audit_recorded": True,
        "provider_calls": 0,
        "production_changes": False,
    }



def enable_all_validated_adapters(principal: dict, confirmation: str,
                                  reason: str = "") -> dict:
    """Atomically enable the complete validated AI6 adapter set for one owner."""
    init_ai6_activation_db()
    owner_id = _owner_id(principal)
    adapter_ids = validated_adapter_ids()
    if len(adapter_ids) != 12:
        raise HTTPException(409, {
            "error": "validated_adapter_set_mismatch",
            "expected_count": 12,
            "actual_count": len(adapter_ids),
        })
    if confirmation != "ENABLE ALL 12 AI6 ADAPTERS":
        raise HTTPException(422, "Точное пакетное подтверждение не совпадает.")
    with connect() as db:
        for adapter_id in adapter_ids:
            db.execute(
                "INSERT INTO ai6_adapter_activation "
                "(owner_id, adapter_id, enabled, activated_at, updated_at) "
                "VALUES (?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) "
                "ON CONFLICT(owner_id, adapter_id) DO UPDATE SET "
                "enabled=1, activated_at=CURRENT_TIMESTAMP, updated_at=CURRENT_TIMESTAMP",
                (owner_id, adapter_id),
            )
            _audit(db, owner_id, adapter_id, "enabled", _actor_type(principal), reason)
    status = activation_status(principal)
    if status["enabled_count"] != 12 or set(status["enabled_adapter_ids"]) != set(adapter_ids):
        raise HTTPException(500, "Проверка пакетной активации не прошла.")
    return {
        "updated": True,
        "enabled_count": status["enabled_count"],
        "validated_adapter_count": status["validated_adapter_count"],
        "enabled_adapter_ids": status["enabled_adapter_ids"],
        "audit_records_created": 12,
        "automatic_chat_routing": False,
        "provider_calls": 0,
        "production_changes": False,
        "verified": True,
    }

def require_enabled_adapters(principal: dict, adapter_ids: list[str],
                             operation: str = "run") -> None:
    init_ai6_activation_db()
    owner_id = _owner_id(principal)
    requested = sorted(set(adapter_ids))
    allowed = set(validated_adapter_ids())
    unknown = sorted(set(requested) - allowed)
    if unknown:
        raise HTTPException(422, {"error": "unvalidated_adapter_requested", "adapter_ids": unknown})
    if not requested:
        raise HTTPException(422, "Не переданы адаптеры для запуска.")
    with connect() as db:
        rows = db.execute(
            "SELECT adapter_id FROM ai6_adapter_activation "
            "WHERE owner_id=? AND enabled=1",
            (owner_id,),
        ).fetchall()
        enabled = {row["adapter_id"] for row in rows}
        blocked = sorted(set(requested) - enabled)
        if blocked:
            for adapter_id in blocked:
                _audit(db, owner_id, adapter_id, "blocked_" + operation,
                       _actor_type(principal), "Activation required")
        else:
            for adapter_id in requested:
                _audit(db, owner_id, adapter_id, "authorized_" + operation,
                       _actor_type(principal))
    if blocked:
        raise HTTPException(409, {
            "error": "adapter_activation_required",
            "disabled_adapter_ids": blocked,
            "message": "Сначала отдельно активируйте каждый проверенный адаптер.",
        })


def activation_audit(principal: dict, limit: int = 50) -> dict:
    init_ai6_activation_db()
    owner_id = _owner_id(principal)
    bounded_limit = max(1, min(int(limit), 100))
    with connect() as db:
        rows = db.execute(
            "SELECT adapter_id, action, actor_type, reason, created_at "
            "FROM ai6_activation_audit WHERE owner_id=? ORDER BY id DESC LIMIT ?",
            (owner_id, bounded_limit),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows)}
