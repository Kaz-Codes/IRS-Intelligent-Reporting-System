import json
from typing import Any, Dict, List, Optional

from sqlalchemy import text

from backend.config import get_app_engine
from backend.database.catalog import missing_relations

_TABLE = "chatbot_messages"

_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    id          BIGSERIAL PRIMARY KEY,
    thread_id   TEXT        NOT NULL,
    user_id     INTEGER,
    role        TEXT        NOT NULL,
    content     TEXT        NOT NULL,
    route       TEXT,
    sql_text    TEXT,
    row_count   INTEGER,
    meta        JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS {_TABLE}_thread_idx  ON {_TABLE} (thread_id, id);
CREATE INDEX IF NOT EXISTS {_TABLE}_user_idx    ON {_TABLE} (user_id, created_at DESC);
"""


_FK = f"""
ALTER TABLE {_TABLE}
  ADD CONSTRAINT {_TABLE}_user_fk
  FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
"""


_OBJECTS = (_TABLE, f"{_TABLE}_thread_idx", f"{_TABLE}_user_idx")

_ready = False


def ensure_table() -> bool:

    global _ready
    if _ready:
        return True
    try:
        with get_app_engine().begin() as conn:
            if missing_relations(conn, _OBJECTS):
                conn.execute(text(_DDL))
        _ready = True
    except Exception:
        _ready = False
    if _ready:
        _link_to_users()
    return _ready


def _link_to_users() -> None:

    try:
        with get_app_engine().begin() as conn:
            exists = conn.execute(
                text(
                    "SELECT 1 FROM pg_constraint WHERE conname = :n "
                    "AND conrelid = CAST(:t AS regclass)"
                ),
                {"n": f"{_TABLE}_user_fk", "t": _TABLE},
            ).first()
            if not exists:
                conn.execute(text(_FK))
    except Exception:
        pass


def log_turn(
    thread_id: str,
    user_id: Optional[int],
    question: str,
    answer: str,
    route: str = "",
    sql_text: str = "",
    row_count: Optional[int] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> None:

    if not ensure_table():
        return
    try:
        with get_app_engine().begin() as conn:
            conn.execute(
                text(
                    f"INSERT INTO {_TABLE} "
                    "(thread_id, user_id, role, content) "
                    "VALUES (:t, :u, 'user', :c)"
                ),
                {"t": thread_id, "u": user_id, "c": question},
            )
            conn.execute(
                text(
                    f"INSERT INTO {_TABLE} "
                    "(thread_id, user_id, role, content, route, sql_text, row_count, meta) "
                    "VALUES (:t, :u, 'assistant', :c, :r, :s, :n, CAST(:m AS JSONB))"
                ),
                {
                    "t": thread_id,
                    "u": user_id,
                    "c": answer,
                    "r": route or None,
                    "s": sql_text or None,
                    "n": row_count,
                    "m": json.dumps(meta or {}, default=str),
                },
            )
    except Exception:
        pass


def thread_owner(thread_id: str) -> Optional[int]:


    if not ensure_table():
        return None
    try:
        with get_app_engine().connect() as conn:
            row = conn.execute(
                text(
                    f"SELECT user_id FROM {_TABLE} "
                    "WHERE thread_id = :t AND user_id IS NOT NULL "
                    "ORDER BY id LIMIT 1"
                ),
                {"t": thread_id},
            ).first()
        return row[0] if row else None
    except Exception:
        return None


def answer_owned_by(thread_id: str, turn_id: str, user_id: int) -> bool:


    if not thread_id or not turn_id or user_id is None:
        return False
    with get_app_engine().connect() as conn:
        row = conn.execute(
            text(
                f"""
                SELECT 1 FROM {_TABLE} a
                 WHERE a.thread_id = :t AND a.role = 'assistant'
                   AND a.meta ->> 'turn_id' = :turn
                   AND (SELECT o.user_id FROM {_TABLE} o
                         WHERE o.thread_id = :t AND o.user_id IS NOT NULL
                         ORDER BY o.id LIMIT 1) = :u
                 LIMIT 1
                """
            ),
            {"t": thread_id, "turn": turn_id, "u": user_id},
        ).first()
    return row is not None


def recent_threads(user_id: int, limit: int = 20) -> List[Dict[str, Any]]:

    if not ensure_table():
        return []
    try:
        with get_app_engine().connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT thread_id,
                           MIN(created_at) AS started_at,
                           MAX(created_at) AS last_at,
                           COUNT(*) FILTER (WHERE role = 'user') AS questions,
                           (ARRAY_AGG(content ORDER BY id)
                              FILTER (WHERE role = 'user'))[1] AS first_question
                    FROM {_TABLE}
                    WHERE user_id = :u
                    GROUP BY thread_id
                    ORDER BY MAX(created_at) DESC
                    LIMIT :n
                    """
                ),
                {"u": user_id, "n": limit},
            ).mappings().all()
        return [dict(r) for r in rows]
    except Exception:
        return []
