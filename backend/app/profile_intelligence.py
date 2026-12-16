"""Cross-session style preference learning from explicit answer ratings.

Only preference labels and ratings are aggregated; message contents are never copied
into this profile signal. The deployment currently has one shared bearer-auth profile.
"""
from __future__ import annotations

from typing import Optional

ALLOWED_PREFERENCES = {"concise", "detailed", "examples", "steps", "verify"}


def init_profile_intelligence_db(connect):
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS profile_feedback_events (
                session_id TEXT NOT NULL,
                message_id TEXT NOT NULL,
                preference TEXT,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(session_id, message_id)
            )
        """)
        db.execute(
            "CREATE INDEX IF NOT EXISTS profile_feedback_events_preference "
            "ON profile_feedback_events(preference, rating)"
        )


def record_profile_feedback(db, session_id: str, message_id: str,
                            rating: int, preference: Optional[str]) -> None:
    """Upsert one rated answer so edits never double-count the same message."""
    if preference not in ALLOWED_PREFERENCES:
        preference = None
    db.execute(
        "INSERT INTO profile_feedback_events(session_id, message_id, preference, rating) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(session_id, message_id) DO UPDATE SET "
        "preference = excluded.preference, rating = excluded.rating, "
        "updated_at = CURRENT_TIMESTAMP",
        (session_id, message_id, preference, rating),
    )
    db.execute(
        "DELETE FROM profile_feedback_events WHERE (session_id, message_id) NOT IN "
        "(SELECT session_id, message_id FROM profile_feedback_events "
        "ORDER BY updated_at DESC, session_id, message_id LIMIT 500)"
    )


def get_profile_feedback_preferences(
    db, limit: int = 3, user_id: Optional[str] = None
) -> list[str]:
    """Return repeated positive preferences, scoped to one account when supplied."""
    where = "preference IS NOT NULL"
    parameters: list[object] = []
    if user_id:
        # Signed session IDs are u1.<immutable-user-id>.<nonce>.<signature>.
        # UUID user IDs contain no SQL LIKE wildcard characters.
        where += " AND session_id LIKE ?"
        parameters.append("u1." + user_id + ".%")
    parameters.append(max(1, min(int(limit), 5)))
    rows = db.execute(
        "SELECT preference, "
        "SUM(CASE WHEN rating >= 4 THEN 1 ELSE 0 END) AS positive_count, "
        "SUM(CASE WHEN rating <= 2 THEN 1 ELSE 0 END) AS negative_count "
        "FROM profile_feedback_events WHERE " + where + " "
        "GROUP BY preference "
        "HAVING positive_count >= 2 AND positive_count > negative_count "
        "ORDER BY (positive_count - negative_count) DESC, positive_count DESC, preference "
        "LIMIT ?",
        tuple(parameters),
    ).fetchall()
    return [row["preference"] for row in rows]
