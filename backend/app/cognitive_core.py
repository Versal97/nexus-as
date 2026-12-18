"""VERSAL Cognitive Core 1.0.

A transparent instruction layer for perception, understanding, forecasting,
permission-aware action planning, and emotionally aware communication. It does
not provide consciousness, subjective feelings, or physical-world perception.
"""
from fastapi import APIRouter, Depends

from .security import auth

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
