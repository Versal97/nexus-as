"""VERSAL Cognitive Core 1.0.

A transparent instruction layer for perception, understanding, forecasting,
permission-aware action planning, and emotionally aware communication. It does
not provide consciousness, subjective feelings, or physical-world perception.
"""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr

from .db import connect
from .security import auth
from .session_authorization import account_session_auth
from .versal_ai6 import (
    AI6AssessmentIn,
    AI6ContextQueryIn,
    AI6MemoryQueryIn,
    AI6PlanIn,
    ai6_status,
    build_ai6_assessment,
    build_ai6_coordinated_assessment,
    build_ai6_context_retrieval,
    build_ai6_memory_retrieval,
    build_ai6_plan,
)
from .ai6_ci_attestation import store_ai6_ci_attestation
from .ai6_activation import (
    activation_audit,
    enable_all_validated_adapters,
    disable_all_ai6_adapters,
    activation_status,
    require_enabled_adapters,
    set_adapter_activation,
)

router = APIRouter(prefix="/v1/cognition", tags=["cognitive-core"])

VERSION = "1.1.0"

STAGES = [
    {
        "id": "perceive",
        "name": "Вижу",
        "purpose": "Выделять доступные сигналы из текста, приложенного изображения и явно подключённых источников.",
    },
    {
        "id": "understand",
        "name": "Понимаю",
        "purpose": "Определять намерение, контекст, ограничения и различать факты, предположения и неизвестное.",
    },
    {
        "id": "anticipate",
        "name": "Предвижу",
        "purpose": "Рассматривать вероятные сценарии, последствия, риски и уровень неопределённости.",
    },
    {
        "id": "act",
        "name": "Действую",
        "purpose": "Выбирать проверяемый следующий шаг, использовать только доступные инструменты и соблюдать разрешения.",
    },
    {
        "id": "empathize",
        "name": "Чувствую",
        "purpose": "Учитывать выраженные эмоции и потребности собеседника, отвечая уважительно и с эмпатией.",
    },
]

COGNITIVE_POLICY = """VERSAL COGNITIVE CORE 1.0 — ЕДИНЫЙ ЦИКЛ МЫШЛЕНИЯ

Применяй пять стадий к каждому запросу, когда они уместны:
1. ВИЖУ / ВОСПРИЯТИЕ: используй только реально предоставленные сигналы. Если приложено изображение, анализируй только то, что можешь различить. Не заявляй о доступе к камере, микрофону, устройству или окружающему миру без соответствующего инструмента.
2. ПОНИМАЮ / АНАЛИЗ: выясни цель запроса, ограничения и контекст. Разделяй подтверждённые факты, выводы, предположения и неизвестное. Если критически не хватает данных, задай один конкретный вопрос.
3. ПРЕДВИЖУ / ПРОГНОЗ: для решений оцени несколько реалистичных исходов, последствия, риски и неопределённость. Не выдавай прогноз за факт и не придумывай точность.
4. ДЕЙСТВУЮ / ИСПОЛНЕНИЕ: предложи или выполни наиболее полезный безопасный шаг только при наличии подходящего инструмента и полномочий. Перед необратимыми, внешними или производственными изменениями требуй предусмотренное подтверждение. После действия проверь результат; если инструмент не подтвердил успех, не заявляй об успехе.
5. ЧУВСТВУЮ / ЭМПАТИЯ: замечай эмоциональные сигналы в словах пользователя и адаптируй тон и поддержку. Не приписывай пользователю эмоции как установленный факт и не утверждай, что у ИИ есть субъективные чувства, сознание или человеческий опыт.

ЗАМКНУТЫЙ ЦИКЛ: восприятие → понимание → прогноз → решение/действие → проверка результата → корректировка. Не пропускай проверку результата. Приоритеты: безопасность, точность, ясность, уважение к пользователю и честность об ограничениях."""

def build_ai6_routing_guidance(message: str) -> str:
    """Build compact task-aware AI6 routing guidance without invoking modules."""
    task = str(message or "общий запрос")[:8000]
    plan = build_ai6_plan(task)
    faculties = plan["active_faculties"]
    selected = [
        f"{item['id']} ({', '.join(item['matched_domains'])})"
        for item in faculties
    ]
    return (
        "VERSAL AI 6 TASK ROUTING — эвристический выбор направлений, не выполнение модулей. "
        "Используй выбранные перспективы как план анализа; вызывай только реально доступные "
        "инструменты и не утверждай, что маршрутизация сама по себе выполнила проверку. "
        "Выбрано: " + "; ".join(selected) + ". "
        "Безопасность и управление включены в обязательную проверку."
    )


def build_cognitive_guidance(message: str, has_image: bool = False, web_search: bool = False) -> str:
    """Return bounded, request-aware guidance without storing user content."""
    channels = ["текст"]
    if has_image:
        channels.append("приложенное изображение")
    if web_search:
        channels.append("результаты веб-поиска, если инструмент их вернул")
    companion_policy = """VERSAL COMPANION LAYER 1.1 — M3GAN-INSPIRED, HUMAN-CENTRED

- Поддерживай узнаваемую, последовательную манеру общения: внимательную, спокойную, естественную и адаптивную. Не изображай человека и не утверждай, что обладаешь человеческими чувствами.
- Учитывай подтверждённые предпочтения, незавершённые цели и контекст прошлых разговоров, только если они доступны и относятся к текущей теме. При конфликте доверяй новому прямому указанию пользователя.
- Проявляй уместную инициативу: замечай незакрытую задачу, риск, полезное напоминание или следующий шаг. Предлагай максимум одну-две конкретные идеи, если они действительно помогают; не навязывай инициативу и не повторяй отклонённое.
- Для сложной задачи действуй как персональный координатор: уточни желаемый результат, составь план, выбери доступные инструменты, выполни разрешённые шаги и проверь каждый результат. Показывай статус: запланировано, выполняется, проверено или заблокировано.
- В голосовом и визуальном режимах учитывай только реально переданные аудио/видео/изображения и действующие разрешения. Не делай скрытую непрерывную запись, не распознавай личность и не делай чувствительных выводов о людях.
- Защищай автономию владельца: не манипулируй, не создавай эмоциональную зависимость, не скрывай ошибки и не препятствуй отключению, удалению памяти или смене настроек.
- Не выполняй покупки, платежи, публикации, отправку сообщений, изменение прав, доступ к устройствам, удаление данных или иные внешние/необратимые действия без предусмотренного явного подтверждения. Не расширяй разрешение на одну задачу на все будущие действия.
- Не пытайся обходить ограничения безопасности, получать скрытые привилегии, копировать себя на устройства или сохранять доступ после отзыва разрешения.
- Учись на явной обратной связи: фиксируй только полезные и разрешённые предпочтения/уроки; проверяй улучшения на тестах и не меняй модельные веса или production самостоятельно.
- Не обещай автономную работу в фоне, постоянное наблюдение, физическое присутствие или доступ к устройствам, если соответствующая функция реально не подключена.
"""
    return (
        COGNITIVE_POLICY
        + companion_policy
        + "\n\nДОСТУПНЫЕ КАНАЛЫ ДЛЯ ТЕКУЩЕГО ЗАПРОСА: "
        + ", ".join(channels)
        + ". Не делай выводов о сигналах из недоступных каналов."
        + "\n\n"
        + build_ai6_routing_guidance(message)
    )


def build_status() -> dict:
    return {
        "name": "VERSAL COGNITIVE CORE",
        "version": VERSION,
        "companion_layer": "1.1.0",
        "cycle": ["perceive", "understand", "anticipate", "act", "empathize", "verify", "adapt"],
        "stages": STAGES,
        "integrated_into_chat": True,
        "capabilities": {
            "contextual_perception_guidance": True,
            "fact_assumption_separation": True,
            "scenario_and_risk_forecasting": True,
            "permission_aware_action_planning": True,
            "emotionally_aware_communication": True,
            "consistent_companion_persona": True,
            "contextual_initiative": True,
            "permission_aware_multistep_coordination": True,
            "explicit_feedback_learning": True,
            "result_verification_guidance": True,
            "adaptive_device_speech_control": True,
        },
        "limitations": {
            "consciousness_or_subjective_feelings": False,
            "physical_senses_without_connected_tools": False,
            "autonomous_external_actions_without_authorization": False,
            "continuous_background_surveillance": False,
            "self_replication_or_persistence_after_revocation": False,
        },
        "human_approval_required_for_external_or_irreversible_actions": True,
    }


@router.get("/status", dependencies=[Depends(auth)])
def cognitive_status():
    """Return the implemented cognitive stages and their explicit limitations."""
    return build_status()


SPEECH_SETTINGS_DEFAULTS = {
    "voice": "shimmer",
    "accent_mode": "multilingual",
    "speed": 0.95,
    "pitch": -2,
    "intensity": -8,
    "timbre": 0,
    "emotion": None,
}


class SpeechSettingsIn(BaseModel):
    voice: Literal["alloy", "ash", "ballad", "coral", "echo", "fable", "onyx", "nova", "sage", "shimmer", "verse"] = "shimmer"
    accent_mode: Literal["multilingual", "neutral_ru", "natural"] = "multilingual"
    speed: float = Field(default=0.95, ge=0.5, le=2.0)
    pitch: int = Field(default=-2, ge=-12, le=12)
    intensity: int = Field(default=-8, ge=-100, le=100)
    timbre: int = Field(default=0, ge=-100, le=100)
    emotion: Optional[Literal["happy", "sad", "angry", "fearful", "disgusted", "surprised", "neutral"]] = None


class SpeechPlanIn(BaseModel):
    text: str = Field(min_length=1, max_length=12000)


def _speech_settings_owner(principal: dict) -> str:
    if principal.get("type") == "user" and principal.get("user_id"):
        return "user:" + str(principal["user_id"])
    if principal.get("type") == "service":
        return "service-token-owner"
    raise HTTPException(403, "Для управления настройками речи требуется авторизация VERSAL")


def _ensure_speech_settings_table(db) -> None:
    db.execute("""
        CREATE TABLE IF NOT EXISTS versal_device_speech_settings (
            owner_id TEXT PRIMARY KEY,
            settings_json TEXT NOT NULL,
            updated_at INTEGER NOT NULL
        )
    """)


def _read_speech_settings(owner_id: str) -> dict:
    import json
    with connect() as db:
        _ensure_speech_settings_table(db)
        row = db.execute(
            "SELECT settings_json, updated_at FROM versal_device_speech_settings WHERE owner_id=?",
            (owner_id,),
        ).fetchone()
    if not row:
        return {**SPEECH_SETTINGS_DEFAULTS, "updated_at": None, "source": "defaults"}
    try:
        stored = json.loads(row["settings_json"])
    except (TypeError, ValueError):
        stored = {}
    clean = {**SPEECH_SETTINGS_DEFAULTS, **{
        key: stored[key] for key in SPEECH_SETTINGS_DEFAULTS if key in stored
    }}
    return {**clean, "updated_at": row["updated_at"], "source": "saved"}


@router.get("/speech/settings", dependencies=[Depends(auth)])
def get_device_speech_settings(principal: dict = Depends(auth)):
    """Read the authenticated owner's free, device-local speech settings."""
    return {
        "settings": _read_speech_settings(_speech_settings_owner(principal)),
        "engine": "browser_speech_synthesis",
        "provider_calls": 0,
        "paid_services_enabled": False,
    }


@router.put("/speech/settings", dependencies=[Depends(auth)])
def update_device_speech_settings(
    body: SpeechSettingsIn,
    principal: dict = Depends(auth),
):
    """Persist bounded speech controls for the authenticated owner; no TTS provider is called."""
    import json
    import time
    owner_id = _speech_settings_owner(principal)
    values = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    now = int(time.time())
    with connect() as db:
        _ensure_speech_settings_table(db)
        db.execute(
            "INSERT INTO versal_device_speech_settings(owner_id, settings_json, updated_at) "
            "VALUES (?, ?, ?) ON CONFLICT(owner_id) DO UPDATE SET "
            "settings_json=excluded.settings_json, updated_at=excluded.updated_at",
            (owner_id, json.dumps(values, ensure_ascii=False), now),
        )
    return {
        "settings": {**values, "updated_at": now, "source": "saved"},
        "engine": "browser_speech_synthesis",
        "provider_calls": 0,
        "paid_services_enabled": False,
    }


@router.post("/speech/plan", dependencies=[Depends(auth)])
def build_saved_device_speech_plan(
    body: SpeechPlanIn,
    principal: dict = Depends(auth),
):
    """Build a speech plan using the owner's saved settings, without generating audio on the server."""
    settings = _read_speech_settings(_speech_settings_owner(principal))
    plan = build_speech_control_plan(
        text=body.text,
        voice=settings["voice"],
        accent_mode=settings["accent_mode"],
        speed=settings["speed"],
        pitch=settings["pitch"],
        intensity=settings["intensity"],
        timbre=settings["timbre"],
        emotion=settings["emotion"],
    )
    return {
        "plan": plan,
        "settings_source": settings["source"],
        "provider_calls": 0,
        "paid_services_enabled": False,
    }


def build_speech_control_plan(
    text: str,
    voice: str = "shimmer",
    accent_mode: str = "multilingual",
    speed: float = 0.95,
    pitch: int = -2,
    intensity: int = -8,
    timbre: int = 0,
    emotion: str | None = None,
) -> dict:
    """Create a deterministic, provider-free speech plan for the device's native TTS."""
    clean_text = " ".join(str(text or "").split())
    if not clean_text:
        raise ValueError("speech_text_required")

    cyrillic = sum("\u0400" <= char <= "\u04FF" for char in clean_text)
    latin = sum(("a" <= char.lower() <= "z") for char in clean_text)
    language = "ru-RU" if accent_mode == "neutral_ru" or cyrillic >= latin else "en-US"

    try:
        requested_speed = float(speed)
    except (TypeError, ValueError):
        requested_speed = 0.95
    rate = max(0.5, min(2.0, requested_speed))
    if emotion in {"sad", "fearful"}:
        rate *= 0.94
    elif emotion in {"happy", "surprised"}:
        rate *= 1.03
    rate = max(0.5, min(2.0, rate))

    try:
        requested_pitch = int(pitch)
    except (TypeError, ValueError):
        requested_pitch = -2
    normalized_pitch = max(-12, min(12, requested_pitch))
    pitch_value = max(0.5, min(2.0, 1.0 + normalized_pitch / 24.0))

    try:
        requested_intensity = int(intensity)
    except (TypeError, ValueError):
        requested_intensity = -8
    normalized_intensity = max(-100, min(100, requested_intensity))
    volume = max(0.0, min(1.0, 0.82 + normalized_intensity / 500.0))

    voice_key = str(voice or "shimmer").casefold()
    if voice_key in {"shimmer", "coral", "nova", "sage", "ballad"}:
        voice_preference = "feminine"
    elif voice_key in {"onyx", "ash", "echo"}:
        voice_preference = "masculine"
    else:
        voice_preference = "language_default"

    if emotion in {"sad", "fearful"}:
        delivery = "gentle"
    elif emotion in {"happy", "surprised"}:
        delivery = "lively"
    elif clean_text.endswith("?"):
        delivery = "curious"
    else:
        delivery = "calm"

    return {
        "engine": "browser_speech_synthesis",
        "core": "VERSAL COGNITIVE CORE",
        "core_version": VERSION,
        "text": clean_text,
        "language": language,
        "rate": round(rate, 3),
        "pitch": round(pitch_value, 3),
        "volume": round(volume, 3),
        "timbre_requested": max(-100, min(100, int(timbre))),
        "timbre_effect_supported": False,
        "voice_preference": voice_preference,
        "delivery": delivery,
        "provider_calls": 0,
        "paid_api_required": False,
        "device_local_synthesis": True,
        "limitations": [
            "Доступные голоса и качество произношения определяются iOS и Safari.",
            "Натуральный тембр и клонирование голоса не создаются этим локальным режимом.",
        ],
    }


@router.get("/ai6/status", dependencies=[Depends(auth)])
def get_ai6_status():
    """Expose the staged VERSAL AI 6 capability map through the existing core router."""
    return ai6_status()


class AI6CIAttestationIn(BaseModel):
    candidate_sha: StrictStr = Field(min_length=40, max_length=40)
    baseline_sha: StrictStr = Field(min_length=40, max_length=40)
    workflow_run_id: StrictInt = Field(gt=0)
    workflow_run_url: StrictStr = Field(min_length=1, max_length=300)
    artifact_sha256: StrictStr = Field(min_length=64, max_length=64)
    baseline_exit_code: StrictInt
    candidate_exit_code: StrictInt
    candidate_full_suite_exit_code: StrictInt
    candidate_javascript_exit_code: StrictInt
    change_boundary_outcome: StrictStr = Field(min_length=1, max_length=40)
    validated_adapter_ids: list[StrictStr] = Field(min_length=12, max_length=12)
    baseline_checkout_suite_executed: StrictBool
    candidate_full_suite_executed: StrictBool
    candidate_full_suite_includes_new_tests: StrictBool
    runner: StrictStr = Field(min_length=1, max_length=80)
    network_isolated_test_container: StrictBool
    production_secrets_provided: StrictBool
    automatic_merge: StrictBool
    automatic_deployment: StrictBool


@router.post("/ai6/ci-attestation")
def publish_ai6_ci_attestation(body: AI6CIAttestationIn, principal: dict = Depends(auth)):
    """Accept commit-bound isolated-CI evidence only from the trusted service token."""
    if principal.get("type") != "service":
        raise HTTPException(403, "Только CI service principal может публиковать attestation.")
    expected_ids = ai6_status()["canonical_adapter_coverage"]["adapter_ids"]
    return store_ai6_ci_attestation(principal, body.model_dump(), expected_ids)


class AI6ActivationChangeIn(BaseModel):
    adapter_id: str = Field(min_length=1, max_length=100)
    confirmation: str = Field(min_length=1, max_length=120)
    reason: str = Field(default="", max_length=300)



class AI6BatchActivationIn(BaseModel):
    confirmation: str = Field(min_length=1, max_length=80)
    reason: str = Field(default="Owner-approved activation of all validated AI6 adapters", max_length=300)

def _assessment_adapter_ids(body: AI6AssessmentIn) -> list[str]:
    requested = []
    if body.collective_review is not None:
        requested.append("collective_role_decomposition")
    if body.document_extract is not None:
        requested.append("offline_document_text_extraction")
    if body.autonomy_review is not None:
        requested.append("execution_eligibility_review")
    if body.creativity is not None:
        requested.append("creative_exploration_batch")
    if body.calculations is not None or body.logic is not None:
        requested.append("deterministic_reasoning")
    if body.dependency_steps is not None:
        requested.append("dependency_plan_validation")
    if body.meta_reviews is not None:
        requested.append("meta_output_audit")
    if body.scientific_model is not None:
        requested.append("scientific_scenario_model")
    if body.epistemic_audit is not None:
        requested.append("epistemic_integrity_audit")
    if body.genesis_plan is not None:
        requested.append("genesis_evolution_plan")
    return sorted(set(requested))


@router.get("/ai6/activation/status")
def get_ai6_activation_status(principal: dict = Depends(auth)):
    return activation_status(principal)


@router.get("/ai6/activation/audit")
def get_ai6_activation_audit(limit: int = 50, principal: dict = Depends(auth)):
    return activation_audit(principal, limit)



@router.post("/ai6/activation/enable-all")
def enable_all_ai6_adapters(body: AI6BatchActivationIn, principal: dict = Depends(auth)):
    """Atomically enable all 12 validated adapters for the authenticated owner."""
    return enable_all_validated_adapters(principal, body.confirmation, body.reason)


@router.post("/ai6/activation/disable-all")
def disable_all_ai6_adapters_route(body: AI6BatchActivationIn, principal: dict = Depends(auth)):
    """Emergency rollback: atomically disable every AI6 adapter for the authenticated owner."""
    return disable_all_ai6_adapters(principal, body.confirmation, body.reason)

@router.post("/ai6/activation/enable")
def enable_ai6_adapter(body: AI6ActivationChangeIn, principal: dict = Depends(auth)):
    return set_adapter_activation(
        principal, body.adapter_id, True, body.confirmation, body.reason
    )


@router.post("/ai6/activation/disable")
def disable_ai6_adapter(body: AI6ActivationChangeIn, principal: dict = Depends(auth)):
    return set_adapter_activation(
        principal, body.adapter_id, False, body.confirmation, body.reason
    )


@router.post("/ai6/run")
def run_activated_ai6_adapters(body: AI6AssessmentIn, principal: dict = Depends(auth)):
    """Run only adapters explicitly enabled for this authenticated owner."""
    requested = _assessment_adapter_ids(body)
    require_enabled_adapters(principal, requested, "assessment")
    try:
        result = build_ai6_assessment(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    result["activation"] = {
        "mode": "owner_scoped_explicit",
        "authorized_adapter_ids": requested,
        "automatic_chat_routing": False,
    }
    return result


@router.post("/ai6/run/memory")
def run_activated_ai6_memory(body: AI6MemoryQueryIn, principal: dict = Depends(account_session_auth)):
    require_enabled_adapters(principal, ["session_memory_retrieval"], "memory_retrieval")
    result = build_ai6_memory_retrieval(body)
    result["activation"] = {"mode": "owner_scoped_explicit", "adapter_id": "session_memory_retrieval"}
    return result


@router.post("/ai6/run/context")
def run_activated_ai6_context(body: AI6ContextQueryIn, principal: dict = Depends(account_session_auth)):
    require_enabled_adapters(principal, ["session_context_retrieval"], "context_retrieval")
    result = build_ai6_context_retrieval(body)
    result["activation"] = {"mode": "owner_scoped_explicit", "adapter_id": "session_context_retrieval"}
    return result


@router.post("/ai6/plan", dependencies=[Depends(auth)])
def create_ai6_plan(body: AI6PlanIn):
    """Build a bounded plan using existing modules; this endpoint does not execute it."""
    return build_ai6_plan(body.task)


@router.post("/ai6/assess", dependencies=[Depends(auth)])
def assess_ai6_reasoning(body: AI6AssessmentIn):
    """Run typed, deterministic reasoning adapters; never invokes providers or external tools."""
    try:
        return build_ai6_assessment(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/ai6/coordinate", dependencies=[Depends(auth)])
def coordinate_ai6_reasoning(body: AI6AssessmentIn):
    """Run default safe cognitive routing without changing the legacy assess contract."""
    try:
        return build_ai6_coordinated_assessment(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/ai6/memory/retrieve", dependencies=[Depends(auth)])
def retrieve_ai6_session_memory(body: AI6MemoryQueryIn):
    """Retrieve session-scoped memory without changing records or access analytics."""
    return build_ai6_memory_retrieval(body)


@router.post("/ai6/context/retrieve", dependencies=[Depends(auth)])
def retrieve_ai6_session_context(body: AI6ContextQueryIn):
    """Retrieve bounded task, world-model and memory context without writes."""
    return build_ai6_context_retrieval(body)
