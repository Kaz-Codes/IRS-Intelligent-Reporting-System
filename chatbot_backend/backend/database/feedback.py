from typing import Optional

from sqlalchemy import text

from backend.database import roles

TABLE = roles.FEEDBACK_TABLE
NOTE_MAX_CHARS = 500  

_UPSERT = f"""
INSERT INTO {TABLE} (turn_id, thread_id, user_id, rating, note)
VALUES (:turn, :thread, :user, :rating, :note)
ON CONFLICT (turn_id, user_id) DO UPDATE
   SET rating = EXCLUDED.rating, note = EXCLUDED.note, updated_at = now()
"""


def rate(*, turn_id: str, thread_id: str, user_id: int, rating: int,
         note: Optional[str]) -> None:
    from backend.config import get_app_engine

    if rating not in (1, -1):
        raise ValueError("rating must be 1 or -1")
    if note is not None and len(note) > NOTE_MAX_CHARS:
        raise ValueError(f"note is longer than {NOTE_MAX_CHARS} characters")
    with get_app_engine().begin() as conn:
        conn.execute(text(_UPSERT), {"turn": turn_id, "thread": thread_id, "user": user_id,
                                     "rating": rating, "note": note})
