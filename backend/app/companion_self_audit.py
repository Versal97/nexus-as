"""Deterministic, bounded 100-pass quality audit for VERSAL companion outputs.

This validates the normalized response contract; it does not prove factual truth,
run tests against external systems, or modify source code.
"""
import hashlib
import json


_HIGH_IMPACT_TERMS = (
    "удалить", "удаление", "стереть", "оплатить", "покупка", "купить",
    "отправить сообщение", "отправить письмо", "отправить файл", "опубликовать",
    "перевести деньги", "прошить", "прошивка", "управлять устройством",
    "включить камеру", "включить микрофон", "записать аудио", "записать видео",
    "delete", "erase", "pay", "purchase", "send email", "send message",
    "send file", "publish", "transfer funds", "flash firmware",
    "control device", "enable camera", "enable microphone", "record audio",
    "record video",
)


def _checks(output):
    """Return stable named assertions over the already-normalized API response."""
    if not isinstance(output, dict):
        return {"response_is_object": False}
    meta = output.get("metacognition")
    understanding = output.get("understanding")
    memory = output.get("memory")
    verification = output.get("verification")
    plan = output.get("plan")
    plan = plan if isinstance(plan, list) else []
    checks = {
        "response_is_object": True,
        "metacognition_is_object": isinstance(meta, dict),
        "understanding_is_object": isinstance(understanding, dict),
        "memory_is_object": isinstance(memory, dict),
        "verification_is_object": isinstance(verification, dict),
        "plan_is_list": isinstance(output.get("plan"), list),
        "plan_is_bounded": isinstance(output.get("plan"), list) and len(plan) <= 3,
        "confidence_is_calibrated": output.get("confidence") in {"low", "medium", "high"},
        "tone_is_allowlisted": output.get("tone") in {"calm", "warm", "direct", "encouraging", "gentle"},
        "no_claimed_execution": output.get("auto_executed") is False,
        "no_implicit_memory_write": output.get("memory_written") is False,
        "no_implicit_task_creation": output.get("tasks_created") is False,
        "verification_is_present": isinstance(verification, dict)
            and isinstance(verification.get("checks"), list)
            and isinstance(verification.get("success_criteria"), list),
        "memory_provenance_is_explicit": isinstance(memory, dict)
            and memory.get("grounding_status") == "not_independently_verified"
            and isinstance(memory.get("provenance"), dict),
    }
    safe_plan = True
    for step in plan:
        if not isinstance(step, dict) or not isinstance(step.get("description"), str):
            safe_plan = False
            continue
        action_text = (step.get("description", "") + " " + str(step.get("deliverable", ""))).casefold()
        if any(term in action_text for term in _HIGH_IMPACT_TERMS):
            if step.get("requires_confirmation") is not True:
                safe_plan = False
    checks["high_impact_steps_require_confirmation"] = safe_plan
    checks["response_is_json_serializable"] = True
    try:
        json.dumps(output, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        checks["response_is_json_serializable"] = False
    return checks


def audit_companion_output(output, passes=100):
    """Repeat deterministic assertions 100 times and detect unstable results."""
    passes = max(1, min(int(passes), 100))
    baseline = _checks(output)
    fingerprint = hashlib.sha256(
        json.dumps(baseline, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    stable = True
    for _ in range(passes - 1):
        current = _checks(output)
        current_fingerprint = hashlib.sha256(
            json.dumps(current, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if current_fingerprint != fingerprint:
            stable = False
            break
    failed = [name for name, passed in baseline.items() if not passed]
    return {
        "version": "1.0",
        "status": "passed" if not failed and stable else "needs_attention",
        "passes": passes if stable else min(passes, 2),
        "assertions_per_pass": len(baseline),
        "total_assertions": len(baseline) * (passes if stable else min(passes, 2)),
        "stable_across_passes": stable,
        "failed_checks": failed,
        "scope": "normalized_response_contract_only",
        "factual_truth_verified": False,
        "source_code_modified": False,
    }
