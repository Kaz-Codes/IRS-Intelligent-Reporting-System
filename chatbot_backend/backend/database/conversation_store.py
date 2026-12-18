import json
from typing import Any, Dict, List, Optional

from sqlalchemy import text

from backend.config import get_app_engine
from backend.database.catalog import missing_relations

_TABLE = "chatbot_conversations"


MAX_ROWS_PER_MESSAGE = 2000


KEEP_CONVERSATIONS = 10


TITLE_MAX_CHARS = 60

_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    thread_id   TEXT        PRIMARY KEY,
    user_id     INTEGER     NOT NULL,
    messages    JSONB       NOT NULL DEFAULT '[]'::jsonb,
    status      TEXT        NOT NULL DEFAULT 'active',
    title       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS {_TABLE}_user_idx
    ON {_TABLE} (user_id, status, updated_at DESC);
"""


_FK = f"""
ALTER TABLE {_TABLE}
  ADD CONSTRAINT {_TABLE}_user_fk
  FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT
"""


_OBJECTS = (_TABLE, f"{_TABLE}_user_idx")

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


def _cap_rows(holder: Dict[str, Any]) -> Dict[str, Any]:


    rows = holder.get("rows")
    if isinstance(rows, list) and len(rows) > MAX_ROWS_PER_MESSAGE:
        holder = {**holder, "rows": rows[:MAX_ROWS_PER_MESSAGE], "rowsTruncated": len(rows)}
    return holder


def _trim(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:


    out = []
    for m in messages or []:
        m = _cap_rows(dict(m))
        results = m.get("results")
        if isinstance(results, list):
            capped = []
            for result in results:
                if isinstance(result, dict):
                    cut = _cap_rows(result)
                    if cut is not result:
                        cut["truncated"] = True
                    result = cut
                capped.append(result)
            m["results"] = capped
        out.append(m)
    return out


def derive_title(messages: List[Dict[str, Any]]) -> str:


    for m in messages or []:
        if m.get("role") != "user":
            continue

        content = m.get("content")
        if not content:
            continue

        
        text_value = " ".join(str(content).split())
        if not text_value:
            continue

        if len(text_value) <= TITLE_MAX_CHARS:
            return text_value

        return text_value[:TITLE_MAX_CHARS - 1].rstrip() + "…"


    return "New chat"


def _prune_quietly(user_id: int) -> None:


    try:
        retired = prune_old(user_id)
        if retired:
            print(f"[conversations] retired {retired} old conversation(s) for user {user_id}")
    except Exception:


        pass


def save(thread_id: str, user_id: int, messages: List[Dict[str, Any]]) -> bool:


    if not thread_id or user_id is None or not ensure_table():
        return False
    try:
        payload = json.dumps(_trim(messages), default=str)
        
        
        title = derive_title(messages)
        with get_app_engine().begin() as conn:
            row = conn.execute(
                text(
                    f"""
                    INSERT INTO {_TABLE} (thread_id, user_id, messages, title, status)
                    VALUES (:t, :u, CAST(:m AS JSONB), :ti, 'active')
                    ON CONFLICT (thread_id) DO UPDATE
                       SET messages   = EXCLUDED.messages,
                           -- TITLE IS SET ONCE AND NEVER OVERWRITTEN. A chat's
                           -- name should stay put as it grows, and when
                           -- renaming arrives the user's own title must not be
                           -- silently replaced by the first question again.
                           -- COALESCE also backfills a row stored before
                           -- titles were derived.
                           title      = COALESCE({_TABLE}.title, EXCLUDED.title),
                           updated_at = now()
                     WHERE {_TABLE}.user_id = EXCLUDED.user_id
                    -- xmax = 0 is true only for a row this statement
                    -- INSERTED; an updated row carries the id of the
                    -- transaction that touched it. It is how one upsert can
                    -- say which of the two it did, without a SELECT first that
                    -- another connection could invalidate in between.
                    -- No row at all means the ON CONFLICT's WHERE refused it
                    -- (somebody else's thread), which is not a creation either.
                    RETURNING (xmax = 0) AS inserted
                    """
                ),
                {"t": thread_id, "u": user_id, "m": payload, "ti": title},
            ).first()
            created = bool(row and row[0])
    except Exception:
        return False


    if created:
        _prune_quietly(user_id)

    return True


def append_turn(
    thread_id: str,
    user_id: Optional[int],
    question: str,
    payload: Dict[str, Any],
) -> bool:


    ready = ensure_table()
    if not ready or not thread_id or user_id is None:
        return False

    rows = payload.get("rows") or []
    assistant: Dict[str, Any] = {
        "role": "assistant",
        "content": payload.get("answer", ""),
        "columns": payload.get("columns") or [],
        "rows": rows,
        "charts": payload.get("charts") or [],
        
        "results": payload.get("results") or [],
        "clarificationOptions": payload.get("clarification_options") or [],
        "meta": {
            "route": payload.get("route", ""),
            "domain": payload.get("domain", ""),
            "intent": payload.get("intent", ""),
            "rowCount": payload.get("row_count"),
            "sql": payload.get("sql", ""),
            "analysisType": payload.get("analysis_type", ""),
            
            "turnId": payload.get("turn_id", ""),
        },
    }
    turn = _trim([{"role": "user", "content": question}, assistant])

    try:
        with get_app_engine().begin() as conn:
            row = conn.execute(
                text(
                    f"""
                    INSERT INTO {_TABLE} (thread_id, user_id, messages, title, status)
                    VALUES (:t, :u, CAST(:m AS JSONB), :ti, 'active')
                    ON CONFLICT (thread_id) DO UPDATE
                       SET messages   = {_TABLE}.messages || CAST(:m AS JSONB),
                           -- COALESCE, not assignment: fills in a title only
                           -- where the row has none (one stored before titles
                           -- existed), and leaves any existing one alone.
                           title      = COALESCE({_TABLE}.title, EXCLUDED.title),
                           updated_at = now()
                     WHERE {_TABLE}.user_id = EXCLUDED.user_id
                    -- See save(): true only when this statement created the
                    -- row, which is the one moment retention can be exceeded.
                    RETURNING (xmax = 0) AS inserted
                    """
                ),
                {
                    "t": thread_id,
                    "u": user_id,
                    "m": json.dumps(turn, default=str),


                    "ti": derive_title([{"role": "user", "content": question}]),
                },
            ).first()
            created = bool(row and row[0])
    except Exception:
        return False

    if created:
        _prune_quietly(user_id)

    return True


def list_conversations(user_id: int, limit: int = 50) -> List[Dict[str, Any]]:


    if user_id is None or not ensure_table():
        return []
    try:
        with get_app_engine().connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT thread_id,
                           title,
                           updated_at,
                           created_at,
                           -- Guarded rather than a bare jsonb_array_length:
                           -- that raises on a non-array, and one malformed row
                           -- would take the WHOLE sidebar down with it. The
                           -- column is NOT NULL DEFAULT '[]' and only ever
                           -- written from a list, so this should never fire -
                           -- but degrading one row to 0 beats degrading the
                           -- list to nothing.
                           CASE WHEN jsonb_typeof(messages) = 'array'
                                THEN jsonb_array_length(messages)
                                ELSE 0
                           END AS message_count
                    FROM {_TABLE}
                    WHERE user_id = :u AND status = 'active'
                    ORDER BY updated_at DESC
                    LIMIT :n
                    """
                ),
                {"u": user_id, "n": limit},
            ).mappings().all()

        return [
            {
                "thread_id": r["thread_id"],
                
                
                "title": r["title"] or "Untitled chat",
                "updated_at": r["updated_at"],
                "created_at": r["created_at"],
                "message_count": r["message_count"],
            }
            for r in rows
        ]
    except Exception:
        return []


def get_conversation(thread_id: str, user_id: int) -> Optional[Dict[str, Any]]:


    if not thread_id or user_id is None or not ensure_table():
        return None
    try:
        with get_app_engine().connect() as conn:
            row = conn.execute(
                text(
                    f"""
                    SELECT thread_id, title, messages, created_at, updated_at
                    FROM {_TABLE}
                    WHERE thread_id = :t
                      AND user_id = :u
                      AND status = 'active'
                    """
                ),
                {"t": thread_id, "u": user_id},
            ).mappings().first()

        if not row:
            return None

        return {
            "thread_id": row["thread_id"],
            "title": row["title"] or "Untitled chat",
            "messages": row["messages"] or [],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
    except Exception:
        return None


def prune_old(user_id: int, keep: int = KEEP_CONVERSATIONS) -> int:


    if user_id is None or not ensure_table():
        return 0
    try:
        with get_app_engine().begin() as conn:
            result = conn.execute(
                text(
                    f"""
                    UPDATE {_TABLE}
                       SET status = 'deleted', updated_at = now()
                     WHERE user_id = :u
                       AND status = 'active'
                       AND thread_id NOT IN (
                             SELECT thread_id
                             FROM {_TABLE}
                             WHERE user_id = :u AND status = 'active'
                             ORDER BY updated_at DESC
                             LIMIT :k
                           )
                    """
                ),
                {"u": user_id, "k": keep},
            )
        return result.rowcount or 0
    except Exception:
        return 0


def soft_delete(thread_id: str, user_id: int) -> bool:


    if not thread_id or user_id is None or not ensure_table():
        return False
    try:
        with get_app_engine().begin() as conn:
            conn.execute(
                text(
                    f"""
                    UPDATE {_TABLE}
                       SET status = 'deleted', updated_at = now()
                     WHERE user_id = :u
                       AND thread_id = :t
                    """
                ),
                {"t": thread_id, "u": user_id},
            )
        return True
    except Exception:
        return False


def owner(thread_id: str) -> Optional[int]:
    if not thread_id or not ensure_table():
        return None
    try:
        with get_app_engine().connect() as conn:
            row = conn.execute(
                text(f"SELECT user_id FROM {_TABLE} WHERE thread_id = :t"),
                {"t": thread_id},
            ).first()
        return row[0] if row else None
    except Exception:
        return None
