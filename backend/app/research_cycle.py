"""Orchestrate the evidence-gated VERSAL research cycle.

This endpoint composes existing knowledge approval, Mind Forge synthesis and
adversarial critique. It never approves a proposal or executes generated code.
"""
from fastapi import APIRouter, Depends, HTTPException

from . import mind_forge
from .security import auth
from .session_authorization import account_session_auth

router = APIRouter(prefix="/v1/mind-forge", tags=["VERSAL research cycle"])


@router.post("/research-cycle", dependencies=[Depends(account_session_auth)])
def run_research_cycle(body: mind_forge.KnowledgeForgeIn):
    """Synthesize only approved same-session research, then critique the proposal."""
    synthesis = mind_forge.synthesize_from_approved_knowledge(body)
    item_id = synthesis.get("item_id")
    if not isinstance(item_id, int):
        raise HTTPException(502, "Синтез не вернул идентификатор сохранённого предложения.")

    try:
        review = mind_forge.critique_mind_forge_item(
            item_id, session_id=body.session_id
        )
    except HTTPException as exc:
        # Keep the saved synthesis pending and make the failed stage explicit.
        # The existing /items/{id}/critique endpoint can safely retry this step.
        return {
            "status": "synthesis_pending_critique_failed",
            "item_id": item_id,
            "synthesis": synthesis.get("synthesis"),
            "critique": None,
            "retry_critique": True,
            "failure_status": exc.status_code,
            "approval_required": True,
            "added_to_memory": False,
            "code_executed": False,
            "production_changed": False,
        }

    return {
        "status": "pending_review",
        "item_id": item_id,
        "synthesis": synthesis.get("synthesis"),
        "critique": review.get("critique"),
        "critique_status": review.get("status"),
        "approval_required": True,
        "added_to_memory": False,
        "code_executed": False,
        "production_changed": False,
        "note": "Синтез и критика завершены. Предложение ожидает отдельного решения человека.",
    }
