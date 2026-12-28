"""Opt-in bridge from derived audio/image text into the session World Model.

Raw camera frames and audio bytes are deliberately never persisted by this bridge.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .security import auth
from .session_authorization import account_session_auth
from .world_model import ObservationIn, add_observation

router = APIRouter(prefix="/v1/multimodal", tags=["multimodal-world-model"])

class DerivedObservationIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    modality: str = Field(pattern="^(image|audio)$")
    content: str = Field(min_length=1, max_length=4000)

def persist_derived_observation(session_id: str, modality: str, content: str) -> dict:
    if modality not in {"image", "audio"}:
        raise HTTPException(422, "Поддерживаются только описания изображения и расшифровки аудио.")
    text = (content or "").strip()
    if not text:
        raise HTTPException(422, "Нельзя сохранить пустое наблюдение.")
    if len(text) > 4000:
        text = text[:4000]
    source = "vision_model" if modality == "image" else "speech_transcription"
    prefix = "[Модальность: " + modality + "; производный текст, не исходный файл] "
    result = add_observation(ObservationIn(
        session_id=session_id,
        content=prefix + text,
        source=source,
        evidence="hypothesis",
    ))
    return {"observation_id": result["observation_id"], "session_id": session_id, "modality": modality}

@router.post("/observations", dependencies=[Depends(account_session_auth)])
def store_multimodal_observation(body: DerivedObservationIn):
    return persist_derived_observation(body.session_id, body.modality, body.content)

@router.get("/status", dependencies=[Depends(auth)])
def multimodal_status():
    return {
        "engine": "VERSAL MULTIMODAL WORLD BRIDGE",
        "version": "1.0.0",
        "state": "available",
        "accepted_modalities": ["image_description", "audio_transcript"],
        "storage": "session_scoped_world_observations",
        "raw_media_persisted": False,
        "automatic_ingestion": False,
        "limitations": ["Only derived text is stored.", "Model-generated descriptions and transcripts are labelled as hypotheses.", "No continuous audio-video synchronization is provided."],
    }
