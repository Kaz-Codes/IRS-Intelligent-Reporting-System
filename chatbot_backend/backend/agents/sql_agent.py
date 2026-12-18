from typing import List

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import Field

from backend.agents.analytics_agent import AnalyticsDecision
from backend.answer import errors as answer_errors
from backend.answer import facts as answer_facts
from backend.config import (
    EFFORT_ACCURATE, SQL_MAX_RETRIES, SQL_ROW_LIMIT, ZERO_ROW_RETRY, structured_llm,
)
from backend.context import profile
from backend.context.clock import Window
from backend.context import entities as entities_mod
from backend.context import scope as scope_mod
from backend.metadata.data_profile import profile_text
from backend.metadata.schema import get_schema_text
from backend.prompts.sql_prompt import SQL_SYSTEM_PROMPT, build_limit_rule, build_sql_prompt
from backend.database import traces
from backend.tools import query_cache
from backend.tools.postgres_tools import QueryExecutionError, run_query
from backend.tools.sql_guards import (
    as_hint as guard_hint, check_clock_use, inspect as inspect_sql, stale_window_dates,
)
from backend.tools.tools import (
    UnsafeQueryError, enforce_limit, prepare_sql, relations_read, validate_sql,
)
from backend.context import permissions
from backend.metrics import render as metric_render
from backend.metrics.base import AD_HOC


_ANALYSIS_FIELDS = list(AnalyticsDecision.model_fields.keys())


class GeneratedSQL(AnalyticsDecision):


    sql: str = Field(
        description="A single PostgreSQL SELECT statement. Empty if not answerable."
    )
    explanation: str = Field(
        description="One line on what the query returns, or why none was written."
    )
    tables_used: List[str] = Field(
        description="Tables referenced by the query."
    )
    limit_is_user_requested: bool = Field(
        description=(
            "True ONLY if the query contains a LIMIT that reflects a specific "
            "top-N count the USER explicitly asked for (e.g. 'top 5', 'the 3 "
            "highest'). False when there is no LIMIT, or a LIMIT was added out of "
            "habit rather than because the user asked for exactly that many rows."
        ),
    )


def _predicted_analysis(result: GeneratedSQL) -> dict:


    return result.model_dump(mode="json", include=set(_ANALYSIS_FIELDS))


def generate_sql(state: dict) -> dict:
    question = state.get("rewritten_query") or state.get("user_query", "")


    part = state.get("current_subtask") or {}
    breakdown_by = (part.get("breakdown_by") or "other") if part.get("follow_up") == "breakdown" else None


    cache_state = {}
    if not breakdown_by and not state.get("sql_error") and not state.get("zero_row_retried"):
        key, owner = query_cache.key_for(state)
        cache_state = {"sql_cache_key": key, "sql_cache_owner": owner}
        cached = query_cache.lookup(key, owner) if key else None
        
        
        denied = (permissions.refusal(permissions.from_state(state),
                                      cached.get("tables_used") or relations_read(cached["sql"]))
                  if cached else None)
        if denied:
            return {**cache_state, "sql": "", "permission_denied": denied, "sql_error": ""}
        if cached:
            traces.record_step("query_cache", {
                "hit": True, "key": key[:16], "owner": "this user" if owner else "shared",
                "tables_used": list(cached.get("tables_used") or [])})
            analysis = cached.get("analysis") or {}
            return {
                **cache_state,
                "sql": cached["sql"],
                "sql_explanation": "Reused the stored query for this question.",
                "tables_used": list(cached.get("tables_used") or []),
                "limit_is_user_requested": bool(cached.get("limit_is_user_requested")),
                "sql_from_cache": True,
                "sql_error": "",
                "predicted_analysis": {n: analysis[n] for n in _ANALYSIS_FIELDS if n in analysis},
            }


    body = SQL_SYSTEM_PROMPT.format(
        limit_rule=build_limit_rule(SQL_ROW_LIMIT),
        schema=get_schema_text() + "\n\n" + profile_text(),
    )


    zero_hint = state.get("zero_row_hint", "")
    sql_error = state.get("sql_error", "")


    first_attempt = not sql_error and not zero_hint
    previous_sql = state.get("last_sql", "") if first_attempt else state.get("sql", "")
    follow_up = first_attempt and bool(previous_sql)
    context_blocks = [*state.get("item_context", []), *state.get("context", [])]


    fallback = state.get("scope") or {}
    if fallback.get("fallback_from"):
        context_blocks.append(
            f"The catalogue metric {fallback['fallback_from']} was not used: "
            f"{fallback.get('fallback_reason', '')}. Write a query that applies every "
            "filter the question sets.")


    if zero_hint and not sql_error:
        context_blocks = [
            *context_blocks,
            f"{zero_hint}\n\nThe query that returned nothing:\n{previous_sql}",
        ]
        previous_sql = ""

    prompt = build_sql_prompt(
        question=question,
        intent=state.get("intent", ""),
        entities=entities_mod.named(state.get("entities")),
        context=context_blocks,
        previous_sql=previous_sql,
        error=sql_error,
        period=state.get("period"),
        previous_period=_previous_period(state) if follow_up else None,
        breakdown_by=breakdown_by if follow_up else None,
    )
    
    
    follow_up_state = {"sql_follow_up": True} if follow_up else {}

    try:
        llm = structured_llm(GeneratedSQL, effort=EFFORT_ACCURATE)
        result = llm.invoke(
            [
                SystemMessage(content=profile.system_prompt(body, state, glossary=True)),
                HumanMessage(content=prompt),
            ]
        )
    except Exception as exc:
        return {"sql": "", "error": f"Could not generate a query: {exc}",
                **follow_up_state, **cache_state}

    if not result.sql.strip():


        if ZERO_ROW_RETRY and not state.get("zero_row_retried"):
            return {
                **follow_up_state,
                **cache_state,
                "sql": "",
                "sql_explanation": result.explanation,
                "zero_row_retried": True,
                "zero_row_hint": _NO_SQL_HINT.format(
                    reason=result.explanation or "(no reason given)"
                ),
            }

        return {
            **follow_up_state,
            **cache_state,
            "sql": "",
            "sql_explanation": result.explanation,
            "zero_row_hint": "",
            "error": answer_errors.NOT_IN_DATA + (
                result.explanation or "This question cannot be answered from the available data."),
        }

    return {
        **follow_up_state,
        **cache_state,
        "sql": result.sql,
        "sql_explanation": result.explanation,
        "tables_used": result.tables_used,
        "limit_is_user_requested": result.limit_is_user_requested,
        "sql_from_cache": False,
        
        "zero_row_hint": "",
        
        "sql_error": "",
        
        
        "predicted_analysis": _predicted_analysis(result),
    }


def _looks_empty(rows: list) -> bool:


    if not rows:
        return True
    if len(rows) != 1 or len(rows[0]) != 1:
        return False
    value = next(iter(rows[0].values()))
    return value is None or (isinstance(value, (int, float)) and value == 0)


def _without_null_aggregate(rows: list) -> list:

    if rows and all(all(v is None for v in row.values()) for row in rows):
        return []
    return rows


def _refused(state: dict, sql: str) -> str:


    return permissions.refusal(permissions.from_state(state), relations_read(sql)) or ""


def _execute_metric(state: dict, attempts: int, sql: str) -> dict:


    try:
        safe_sql = validate_sql(sql)
    except UnsafeQueryError as exc:
        return {"sql_attempts": attempts, "sql_error": f"Rejected by safety check: {exc}"}
    denied = _refused(state, safe_sql)
    if denied:
        return {"sql_attempts": attempts, "permission_denied": denied}
    try:
        columns, rows = run_query(safe_sql, state.get("sql_params") or {})
    except QueryExecutionError as exc:
        return {"sql_attempts": attempts, "sql_error": str(exc)}
    rows = _without_null_aggregate(rows)
    scope = metric_render.with_result(state.get("scope") or {}, rows)
    kept = rows[:SQL_ROW_LIMIT]
    scope["rows_omitted"] = len(rows) - len(kept)
    return {
        "sql": safe_sql,
        "sql_attempts": attempts,
        "sql_error": "",
        "columns": columns,
        "retrieved_data": kept,
        "row_count": len(kept),
        "truncated": len(kept) < len(rows),
        "scope": scope,
        
        "facts": answer_facts.compute(rows, complete=True, columns=scope.get("columns")),
    }


def _previous_period(state: dict) -> dict:

    return scope_mod.base_part(state.get("turn_scope")).get("period") or {}


def _ad_hoc_scope(state: dict, rows: list, more_rows: bool) -> dict:


    previous = state.get("scope") or {}
    base = previous if previous.get("metric") == AD_HOC else {}
    window = Window.from_dict(state.get("period"))
    return {
        **base,
        "metric": AD_HOC,
        "period": ({"token": window.token, "start": window.start.isoformat(),
                    "end": window.end.isoformat(), "label": window.label()}
                   if window is not None and window.is_bounded else None),
        "row_count": len(rows),
        "more_rows": more_rows,
        "row_limit": SQL_ROW_LIMIT,
    }


def execute_sql(state: dict) -> dict:
    attempts = state.get("sql_attempts", 0) + 1
    sql = state.get("sql", "")

    if not sql.strip():
        return {"sql_attempts": attempts, "retrieved_data": [], "row_count": 0}

    if state.get("metric_rendered"):
        return _execute_metric(state, attempts, sql)

    try:


        strip_stray = not state.get("limit_is_user_requested", False)
        safe_sql = prepare_sql(sql, 0, strip_uncapped_limit=strip_stray)
    except UnsafeQueryError as exc:
        
        
        return {"sql_attempts": attempts, "sql_error": f"Rejected by safety check: {exc}"}


    denied = _refused(state, safe_sql)
    if denied:
        return {"sql_attempts": attempts, "permission_denied": denied}


    window = Window.from_dict(state.get("period"))
    clock_use = check_clock_use(safe_sql) if window and window.is_bounded else []
    
    
    stale = stale_window_dates(
        safe_sql, _previous_period(state), state.get("period"),
    ) if state.get("sql_follow_up") else []
    if stale:
        if state.get("period_guard_retried"):
            return {
                "sql_attempts": attempts,
                "error": (
                    f"Could not write a query limited to the requested period "
                    f"({window.label()})."
                ),
            }
        start, end_exclusive = window.sql_bounds()
        return {
            "sql_attempts": attempts,
            "period_guard_retried": True,
            "sql_error": (
                f"The period for this question is resolved: {window.label()}, "
                f"inclusive. Your query still uses the previous question's dates "
                f"({', '.join(stale)}). Replace them with the literal dates: "
                f"<date column> >= DATE '{start}' AND <date column> < DATE "
                f"'{end_exclusive}'."
            ),
        }
    if clock_use:
        if state.get("period_guard_retried"):
            return {
                "sql_attempts": attempts,
                "error": (
                    f"Could not write a query limited to the requested period "
                    f"({window.label()})."
                ),
            }
        start, end_exclusive = window.sql_bounds()
        return {
            "sql_attempts": attempts,
            "period_guard_retried": True,
            "sql_error": (
                f"The period for this question is resolved: {window.label()}, "
                f"inclusive. Your query computes dates from the database clock "
                f"({', '.join(clock_use)}). Use the literal dates instead: "
                f"<date column> >= DATE '{start}' AND <date column> < DATE "
                f"'{end_exclusive}', with no CURRENT_DATE, NOW(), "
                f"CURRENT_TIMESTAMP or INTERVAL anywhere in the query."
            ),
        }


    blocking, advisory = inspect_sql(safe_sql)
    if blocking and attempts <= SQL_MAX_RETRIES:
        return {
            "sql_attempts": attempts,
            "sql_error": guard_hint(blocking + advisory),
            "sql_guard_tripped": True,
        }

    try:
        
        
        columns, rows = run_query(enforce_limit(safe_sql, SQL_ROW_LIMIT + 1),
                                  max_rows=SQL_ROW_LIMIT + 1)
    except QueryExecutionError as exc:
        return {"sql_attempts": attempts, "sql_error": str(exc)}
    more_rows = len(rows) > SQL_ROW_LIMIT
    rows = rows[:SQL_ROW_LIMIT]


    rows = _without_null_aggregate(rows)

    out = {
        "sql": safe_sql,
        "sql_attempts": attempts,
        "sql_error": "",
        "columns": columns,
        "retrieved_data": rows,
        "row_count": len(rows),
        "truncated": more_rows,
        "scope": _ad_hoc_scope(state, rows, more_rows),
        
        "facts": answer_facts.compute(rows, complete=not more_rows),
    }


    if ZERO_ROW_RETRY and _looks_empty(rows) and not state.get("zero_row_retried"):
        out["zero_row_retried"] = True
        out["zero_row_hint"] = _ZERO_ROW_HINT
        
        
        if state.get("sql_from_cache"):
            query_cache.forget(state.get("sql_cache_key") or "", state.get("sql_cache_owner"))

    return out


_NO_SQL_HINT = """You returned NO QUERY, saying:

    {reason}

Check that before it is reported to the user as "we do not hold this data",
which is the one answer they cannot verify for themselves.

The usual mistake is looking for a TABLE named after the thing asked about,
when it is really a row IN a table:

- Materials and products are ITEMS, not tables. Scrap, resin, shafts, bars,
  sand, electrodes - all of them are rows in `items`, found by name, and their
  movements are in issuance / purchases_data / stock / store_requisition via
  item_code. There is no scrap table, and there does not need to be. This exact
  mistake declared "no scrap is recorded" for a material with 93 item codes and
  10,311 issuance lines against it.
- Statuses, departments, branches and suppliers are VALUES in a column, not
  tables of their own.
- A category or grouping the user names is usually items.category, or a word
  inside items.name.

So: can the question be answered by matching a NAME or a VALUE in a table that
does exist? If yes, write that query.

Only genuinely absent things stay absent - export paperwork status is the real
example, because no table has a document-status column at all. If after this
check the data really is not there, return empty sql again with the reason, and
it will be reported as such."""


_ZERO_ROW_HINT = """Your previous query ran without error but returned NO ROWS.

That is sometimes the true answer. More often it means the query was too
narrow. Before concluding there is genuinely no data, re-read it for these,
which are the ways this has actually gone wrong here:

- AND where OR was meant. Alternatives ("bar" OR "shaft", "in transit" OR
  "sailing") joined with AND require one row to satisfy all of them, which
  almost nothing does.
- An item filter pinned to ONE item_code when the question was about a
  category or a count across many items.
- A regex that matches nothing: a backslash escape written doubled ('\\\\y')
  looks for a literal backslash. Use '[[:<:]]word[[:>:]]' for whole words.
- A status or category literal that does not exist. Only use values named in
  the business context; never invent one.
- A date window with no data in it, or a join that should be LEFT.

Write a corrected query. If, having checked all of the above, you are satisfied
the answer really is "nothing matches", return the SAME query again - that is a
valid outcome and it will be reported as a genuine zero."""
