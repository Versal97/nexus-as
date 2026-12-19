"""Atomic per-owner reservations for generated voice profiles.

Reservations are persisted before calling an external model so concurrent requests
cannot all pass the profile cap while the expensive generation is in flight.
"""
import time

from fastapi import HTTPException

from .db import connect

MAX_VOICE_PROFILES = 30
RESERVATION_TTL_SECONDS = 60 * 60


def reserve_voice_profile_slot(owner_id: str, reservation_id: str, now: int | None = None) -> None:
    timestamp = int(time.time()) if now is None else int(now)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "DELETE FROM versal_voice_profile_reservations WHERE expires_at <= ?",
            (timestamp,),
        )
        profiles = db.execute(
            "SELECT COUNT(*) AS n FROM versal_voice_profiles WHERE user_id = ?",
            (owner_id,),
        ).fetchone()["n"]
        reservations = db.execute(
            "SELECT COUNT(*) AS n FROM versal_voice_profile_reservations "
            "WHERE user_id = ? AND expires_at > ?",
            (owner_id, timestamp),
        ).fetchone()["n"]
        if int(profiles) + int(reservations) >= MAX_VOICE_PROFILES:
            raise HTTPException(429, "Достигнут лимит: не более 30 собственных голосов")
        db.execute(
            "INSERT INTO versal_voice_profile_reservations "
            "(id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (reservation_id, owner_id, timestamp, timestamp + RESERVATION_TTL_SECONDS),
        )


def release_voice_profile_slot(reservation_id: str, owner_id: str) -> None:
    with connect() as db:
        db.execute(
            "DELETE FROM versal_voice_profile_reservations WHERE id = ? AND user_id = ?",
            (reservation_id, owner_id),
        )
