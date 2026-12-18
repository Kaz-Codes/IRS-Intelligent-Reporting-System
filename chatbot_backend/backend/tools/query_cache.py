from __future__ import annotations

import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text

from backend.config import ENABLE_QUERY_CACHE
from backend.database import roles

TABLE = roles.QUERY_CACHE_TABLE
VIEWS_FILE = Path(__file__).resolve().parents[2] / "database" / "semantic_views.sql"
AD_HOC = "ad_hoc"


def normalise_question(question: Optional[str]) -> str:

    return " ".join(w for w in re.split(r"[\W_]+", (question or "").casefold()) if w)


def key_inputs(state: dict) -> Dict[str, Any]:

    from backend.context.entities import canonical

    entities = dict(state.get("entities") or {})
    codes = {str(c) for c in state.get("item_codes") or [] if c}
    resolved = entities.pop("item_code", None)
    for code in resolved if isinstance(resolved, (list, tuple)) else [resolved]:
        if code:
            codes.add(str(code))
    period = state.get("period") or {}
    parts = (len(state.get("subtask_results") or []) + len(state.get("subtasks") or []) + 1)
    return {
        "route": state.get("route") or "data",
        "metric": AD_HOC,
        "entities": canonical(entities),
        "period": period.get("token"),
        "window": [period.get("start"), period.get("end")],
        "period_stated": bool(state.get("period_stated")),
        "item_codes": sorted(codes),
        "fallback_from": (state.get("scope") or {}).get("fallback_from"),
        "question": normalise_question(state.get("user_query") or state.get("rewritten_query")),
        "part": normalise_question(state.get("rewritten_query")) if parts > 1 else None,
    }


def cache_key(inputs: Dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(inputs, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


def owner_for(state: dict) -> Optional[int]:


    from backend.context import glossary

    user_id = state.get("user_id")
    if user_id is None:
        return None
    return user_id if glossary.user_text(user_id) else None


_CONTINUATION_OPENERS = (
    "what about", "how about", "and what", "and how", "what if", "same for",
    "same but", "now what", "then what", "also", "instead", "but for",
)
_ANAPHORS = {
    "it", "its", "they", "them", "their", "thier", "those", "these", "that",
    "this", "same", "above", "previous", "former", "latter", "one",
}
_FILLER = {
    "a", "an", "the", "me", "us", "please", "can", "you", "tell", "show",
    "give", "what", "whats", "is", "are", "do", "does", "did", "we", "our",
    "have", "has", "of", "in", "on", "for", "to", "and", "there", "any",
    "get", "list", "want", "would", "like", "could", "i",
}
_SELF_CONTAINED_OVERLAP = 0.6


def _content_words(question: str) -> set:
    return {w for w in re.split(r"[^0-9a-z]+", (question or "").lower()) if w and w not in _FILLER}


def is_self_contained(user_query: str, rewritten_query: str) -> bool:


    plain = " ".join((user_query or "").lower().split())
    if not plain or plain.startswith(_CONTINUATION_OPENERS):
        return False
    if _ANAPHORS & set(re.split(r"[^a-z]+", plain)):
        return False
    typed = _content_words(user_query)
    full = _content_words(rewritten_query or user_query)
    if not typed:
        return False
    if not full:
        return True
    return len(typed & full) / len(typed) >= _SELF_CONTAINED_OVERLAP


def eligible(state: dict) -> bool:


    if not ENABLE_QUERY_CACHE:
        return False
    part = state.get("current_subtask") or {}
    if (part.get("follow_up") or "new") != "new":
        return False
    if state.get("sql_error") or state.get("zero_row_retried"):
        return False
    raw = state.get("user_query") or ""
    return is_self_contained(raw, state.get("rewritten_query") or raw)


def key_for(state: dict) -> Tuple[str, Optional[int]]:

    if not eligible(state):
        return "", None
    return cache_key(key_inputs(state)), owner_for(state)


@lru_cache(maxsize=1)
def view_sources() -> Dict[str, Tuple[str, ...]]:

    import sqlglot
    from sqlglot import exp

    from backend.tools.tools import relations_read

    try:
        trees = sqlglot.parse(VIEWS_FILE.read_text(encoding="utf-8"), read="postgres")
    except Exception:
        return {}
    out = {}
    for tree in trees:
        if not isinstance(tree, exp.Create) or str(tree.args.get("kind") or "").upper() != "VIEW":
            continue
        target = tree.this.this if isinstance(tree.this, exp.Schema) else tree.this
        if tree.expression is not None:
            out[target.name.lower()] = tuple(relations_read(tree.expression.sql("postgres")))
    return out


def tables_read(sql: str) -> List[str]:

    from backend.tools.tools import relations_read

    views = view_sources()
    found, todo = set(), list(relations_read(sql))
    while todo:
        name = todo.pop()
        if name not in found:
            found.add(name)
            todo.extend(views.get(name, ()))
    return sorted(found)


_BLOCK_START = re.compile(r"^([a-z_][a-z0-9_]*)\(")


def schema_sections(schema: str) -> Tuple[str, Dict[str, str]]:


    general: List[str] = []
    tables: Dict[str, List[str]] = {}
    current: Optional[str] = None
    for line in (schema or "").splitlines():
        start = _BLOCK_START.match(line)
        if start:
            current = start.group(1)
            tables.setdefault(current, []).append(line)
        elif not line.strip() or line[:1].isspace():
            (tables[current] if current else general).append(line)
        else:
            current = None
            general.append(line)
    return "\n".join(general).strip(), {k: "\n".join(v).strip() for k, v in tables.items()}


def profile_section(profile: Dict[str, Any], table: str) -> str:


    entry = (profile.get("tables") or {}).get(table) or {}
    vocabularies = {col: sorted(str(v.get("value")) for v in values or [])
                    for col, values in (entry.get("vocabularies") or {}).items()}
    return json.dumps({"vocabularies": vocabularies, "patchy": sorted(entry.get("patchy") or {})},
                      sort_keys=True)


def _hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:16]


def _schema_text() -> str:
    from backend.metadata.schema import get_schema_text

    return get_schema_text()


def _profile() -> Dict[str, Any]:
    from backend.metadata.data_profile import get_profile

    return get_profile()


def _profile_version() -> str:
    from backend.context.profile import PROFILE_VERSION

    return PROFILE_VERSION


def _sql_prompt_version() -> str:
    from backend.observability import prompt_version

    return prompt_version("generate_sql") or ""


def _sql_output_version() -> str:


    from backend.agents.sql_agent import GeneratedSQL

    return _hash(json.dumps(GeneratedSQL.model_json_schema(), sort_keys=True))


def versions(schema_notes: Optional[str] = None) -> Dict[str, str]:
    from backend.context import glossary

    if schema_notes is None:
        schema_notes, _ = schema_sections(_schema_text())
    return {
        "glossary": glossary.VERSION,
        "profile": _profile_version(),
        "sql_prompt": _sql_prompt_version(),
        "sql_output": _sql_output_version(),
        "schema_notes": _hash(schema_notes),
    }


def validity(tables: List[str]) -> Optional[Dict[str, Any]]:


    try:
        schema, profile = _schema_text(), _profile()
    except Exception:
        return None
    if not isinstance(profile, dict):
        return None
    notes, sections = schema_sections(schema)
    return {
        "tables": {t: _hash(sections.get(t, ""), profile_section(profile, t)) for t in tables},
        "versions": versions(notes),
    }


_SAME_ROW = "cache_key = :k AND owner_id IS NOT DISTINCT FROM :o"


class PostgresStore:
    def get(self, key: str, owner: Optional[int]) -> Optional[Dict[str, Any]]:
        from backend.config import get_app_engine

        with get_app_engine().connect() as conn:
            row = conn.execute(text(
                f"SELECT cache_key, owner_id, question, sql, tables_used, table_fingerprints, "
                f"versions, analysis, limit_is_user_requested FROM {TABLE} WHERE {_SAME_ROW}"),
                {"k": key, "o": owner}).mappings().first()
        return dict(row) if row else None

    def put(self, row: Dict[str, Any]) -> None:
        from backend.config import get_app_engine

        with get_app_engine().begin() as conn:
            conn.execute(text(
                f"INSERT INTO {TABLE} (cache_key, owner_id, question, sql, tables_used, "
                "table_fingerprints, versions, analysis, limit_is_user_requested) VALUES "
                "(:cache_key, :owner_id, :question, :sql, CAST(:tables_used AS JSONB), "
                "CAST(:table_fingerprints AS JSONB), CAST(:versions AS JSONB), "
                "CAST(:analysis AS JSONB), :limit_is_user_requested) "
                "ON CONFLICT (cache_key, (COALESCE(owner_id, 0))) DO UPDATE SET "
                "question = EXCLUDED.question, sql = EXCLUDED.sql, "
                "tables_used = EXCLUDED.tables_used, "
                "table_fingerprints = EXCLUDED.table_fingerprints, "
                "versions = EXCLUDED.versions, analysis = EXCLUDED.analysis, "
                "limit_is_user_requested = EXCLUDED.limit_is_user_requested, "
                "hits = 0, created_at = now(), last_used_at = now()"),
                {**row, **{c: json.dumps(row[c], default=str) for c in
                           ("tables_used", "table_fingerprints", "versions", "analysis")}})

    def touch(self, key: str, owner: Optional[int]) -> None:
        from backend.config import get_app_engine

        with get_app_engine().begin() as conn:
            conn.execute(text(f"UPDATE {TABLE} SET hits = hits + 1, last_used_at = now() "
                              f"WHERE {_SAME_ROW}"), {"k": key, "o": owner})

    def forget(self, key: str, owner: Optional[int]) -> int:
        from backend.config import get_app_engine

        with get_app_engine().begin() as conn:
            return conn.execute(text(f"DELETE FROM {TABLE} WHERE {_SAME_ROW}"),
                                {"k": key, "o": owner}).rowcount or 0


_store = PostgresStore()
_reported: set = set()


def _fault(action: str, exc: Exception) -> None:


    if (action, type(exc).__name__) not in _reported:
        _reported.add((action, type(exc).__name__))
        print(f"[query cache] {action} failed: {type(exc).__name__}", flush=True)


def lookup(key: str, owner: Optional[int]) -> Optional[Dict[str, Any]]:

    if not ENABLE_QUERY_CACHE or not key:
        return None
    try:
        row = _store.get(key, owner)
    except Exception as exc:
        _fault("lookup", exc)
        return None
    if not row:
        return None
    now = validity(list(row.get("tables_used") or []))
    if now is None or now != {"tables": row.get("table_fingerprints"),
                              "versions": row.get("versions")}:
        return None
    try:
        _store.touch(key, owner)
    except Exception as exc:
        _fault("touch", exc)
    return row


def _analysis(state: dict) -> Dict[str, Any]:


    spec = state.get("forecast_spec") or {}
    return {
        "analysis_type": state.get("analysis_type") or "reporting",
        "forecast_needed": bool(state.get("forecast_needed", False)),
        "period_column": spec.get("period_column"),
        "value_column": spec.get("value_column"),
        "periods_ahead": spec.get("periods_ahead", 3),
        "reorder_analysis": bool(spec.get("reorder_analysis", False)),
        "needs_computation": bool(state.get("needs_computation", False)),
        "computation_task": state.get("computation_task", ""),
        "charts": state.get("charts", []),
        "focus_points": state.get("focus_points", []),
    }


def candidate(state: dict) -> Optional[Dict[str, Any]]:

    from backend.agents.sql_agent import _looks_empty

    if not ENABLE_QUERY_CACHE:
        return None
    key, sql = state.get("sql_cache_key") or "", (state.get("sql") or "").strip()
    part = state.get("current_subtask") or {}
    if not key or not sql or (part.get("follow_up") or "new") != "new":
        return None
    if (state.get("sql_follow_up") or state.get("sql_from_cache")
            or state.get("zero_row_retried") or state.get("metric_rendered")
            or state.get("sql_params") or state.get("error") or state.get("sql_error")):
        return None
    if not state.get("row_count") or _looks_empty(state.get("retrieved_data") or []):
        return None
    tables = tables_read(sql)
    if not tables:
        return None
    return {
        "cache_key": key,
        "owner_id": state.get("sql_cache_owner"),
        "question": normalise_question(state.get("user_query") or ""),
        "sql": sql,
        "tables_used": tables,
        "analysis": _analysis(state),
        "limit_is_user_requested": bool(state.get("limit_is_user_requested")),
    }


def store(entry: Optional[Dict[str, Any]]) -> bool:

    if not ENABLE_QUERY_CACHE or not entry:
        return False
    now = validity(entry["tables_used"])
    if now is None:
        return False
    try:
        _store.put({**entry, "table_fingerprints": now["tables"], "versions": now["versions"]})
    except Exception as exc:
        _fault("store", exc)
        return False
    return True


def forget(key: str, owner: Optional[int]) -> int:

    if not key:
        return 0
    try:
        return _store.forget(key, owner)
    except Exception as exc:
        _fault("forget", exc)
        return 0


def delete_expired(conn, days: int) -> Optional[int]:

    if conn.execute(text("SELECT to_regclass(:t)"), {"t": TABLE}).scalar() is None:
        return None
    return conn.execute(
        text(f"DELETE FROM {TABLE} WHERE last_used_at < now() - make_interval(days => :d)"),
        {"d": days},
    ).rowcount or 0


def main(argv: Optional[List[str]] = None) -> int:
    from backend.config import get_app_engine

    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        with get_app_engine().begin() as conn:
            if "--clear" in argv:
                removed = conn.execute(text(f"DELETE FROM {TABLE}")).rowcount or 0
                print(f"[query cache] cleared {removed} entr(ies)")
                return 0
            row = conn.execute(text(
                f"SELECT count(*) AS entries, count(owner_id) AS owned, "
                f"coalesce(sum(hits), 0) AS hits FROM {TABLE}")).mappings().first()
    except Exception as exc:
        print(f"[query cache] failed: {type(exc).__name__}")
        return 1
    print(f"[query cache] {row['entries']} entr(ies), {row['owned']} owned by one user, "
          f"{row['hits']} hit(s)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
