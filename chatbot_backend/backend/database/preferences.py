from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text as sql

from backend.context.preferences import (
    CATEGORIES, MAX_PER_USER, MAX_TEXT_CHARS, normalise_text,
)
from backend.database import roles

TABLE = roles.PREFERENCE_TABLE


_LOCK_CLASS = 735_724

_COLUMNS = "id, category, text, created_at, updated_at"


class InvalidPreference(ValueError):
    pass


class PreferenceLimitReached(Exception):
    pass


class DuplicatePreference(Exception):
    pass


@dataclass(frozen=True)
class AddResult:
    outcome: str  
    row: Dict[str, Any]


def validate(category: str, text: str) -> Tuple[str, str]:

    if category not in CATEGORIES:
        raise InvalidPreference(f"not a presentation category: {category!r}")
    cleaned = normalise_text(text)
    if not cleaned:
        raise InvalidPreference("a preference cannot be blank")
    if len(cleaned) > MAX_TEXT_CHARS:
        raise InvalidPreference(f"a preference is at most {MAX_TEXT_CHARS} characters")
    return category, cleaned


def _engine():
    from backend.config import get_app_engine

    return get_app_engine()


def _row(mapping) -> Dict[str, Any]:
    return dict(mapping)


def list_for(user_id: int) -> List[Dict[str, Any]]:

    with _engine().connect() as conn:
        rows = conn.execute(
            sql(f"SELECT {_COLUMNS} FROM {TABLE} WHERE user_id = :u ORDER BY id"),
            {"u": user_id},
        ).mappings().all()
    return [_row(r) for r in rows]


def add(user_id: int, category: str, text: str) -> AddResult:

    category, text = validate(category, text)
    with _engine().begin() as conn:
        conn.execute(sql("SELECT pg_advisory_xact_lock(:c, :u)"),
                     {"c": _LOCK_CLASS, "u": user_id})
        existing = conn.execute(
            sql(f"SELECT {_COLUMNS} FROM {TABLE} WHERE user_id = :u AND lower(text) = lower(:t)"),
            {"u": user_id, "t": text},
        ).mappings().first()
        if existing is not None:
            return AddResult("duplicate", _row(existing))
        held = conn.execute(sql(f"SELECT count(*) FROM {TABLE} WHERE user_id = :u"),
                            {"u": user_id}).scalar()
        if held >= MAX_PER_USER:
            raise PreferenceLimitReached()
        row = conn.execute(
            sql(f"INSERT INTO {TABLE} (user_id, category, text) VALUES (:u, :c, :t) "
                f"RETURNING {_COLUMNS}"),
            {"u": user_id, "c": category, "t": text},
        ).mappings().one()
    return AddResult("saved", _row(row))


def update(user_id: int, preference_id: int, category: str, text: str) -> Optional[Dict[str, Any]]:

    category, text = validate(category, text)
    with _engine().begin() as conn:
        conn.execute(sql("SELECT pg_advisory_xact_lock(:c, :u)"),
                     {"c": _LOCK_CLASS, "u": user_id})
        clash = conn.execute(
            sql(f"SELECT 1 FROM {TABLE} WHERE user_id = :u AND lower(text) = lower(:t) "
                "AND id <> :id"),
            {"u": user_id, "t": text, "id": preference_id},
        ).first()
        if clash is not None:
            if _owned(conn, user_id, preference_id):
                raise DuplicatePreference()
            return None
        row = conn.execute(
            sql(f"UPDATE {TABLE} SET category = :c, text = :t, updated_at = now() "
                f"WHERE id = :id AND user_id = :u RETURNING {_COLUMNS}"),
            {"c": category, "t": text, "id": preference_id, "u": user_id},
        ).mappings().first()
    return _row(row) if row is not None else None


def _owned(conn, user_id: int, preference_id: int) -> bool:
    return conn.execute(sql(f"SELECT 1 FROM {TABLE} WHERE id = :id AND user_id = :u"),
                        {"id": preference_id, "u": user_id}).first() is not None


def delete(user_id: int, preference_id: int) -> bool:

    with _engine().begin() as conn:
        result = conn.execute(sql(f"DELETE FROM {TABLE} WHERE id = :id AND user_id = :u"),
                              {"id": preference_id, "u": user_id})
    return result.rowcount == 1
