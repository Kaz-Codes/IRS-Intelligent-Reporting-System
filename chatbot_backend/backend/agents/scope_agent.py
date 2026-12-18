import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END

from backend.agents.response_agent import _extract_text
from backend.agents.sql_agent import _looks_empty
from backend.config import EFFORT_FAST, get_llm
from backend.context import profile
from backend.context import scope as scope_mod
from backend.metrics import registry
from backend.metrics.render import display_sql
from backend.prompts.summary_prompt import SUMMARY_SYSTEM_PROMPT, build_summary_prompt

logger = logging.getLogger(__name__)


KEEPS_BASE = ("clarify", "docs", "smalltalk", "teach", "preference")


def answered(snapshot: dict) -> bool:

    return bool(
        snapshot.get("sql")
        and not snapshot.get("sql_error")
        and not snapshot.get("error")
        and snapshot.get("row_count", 0) > 0
        and not _looks_empty(snapshot.get("retrieved_data") or [])
    )


def _part_sql(snapshot: dict) -> str:


    rendered = (snapshot.get("metric_rendered")
                and registry.is_metric((snapshot.get("scope") or {}).get("metric")))
    if rendered:
        return display_sql(snapshot["sql"], snapshot.get("sql_params") or {})
    return snapshot["sql"]


def remember(state: dict) -> dict:
    route = state.get("route") or ""
    messages = state.get("messages") or []
    out = {"turn_count": int(state.get("turn_count") or 0) + 1}
    parts = []

    if route not in KEEPS_BASE:
        done = [r for r in (state.get("subtask_results") or []) if answered(r)]
        parts = [
            scope_mod.part_scope(r, state.get("period"), state.get("period_stated", False),
                                 sql=r["sql"])
            for r in done
        ]
        if parts:
            out["turn_scope"] = {"question": state.get("turn_query", ""), "parts": parts}
            out["last_sql"] = _part_sql(done[-1])
        else:
            out["turn_scope"] = {}
            out["last_sql"] = ""

    record = scope_mod.turn_record(state, len(messages))
    if record is not None:
        if route not in KEEPS_BASE:
            record = scope_mod.with_parts(record, parts)
        out["summary_log"] = [*(state.get("summary_log") or []), record]
    return out


def route_after_remember(state: dict) -> str:
    return "summarise" if scope_mod.summary_due(state.get("turn_count") or 0) else END


def summarise(state: dict) -> dict:
    log = list(state.get("summary_log") or [])
    fold = scope_mod.older_than_window(log, len(state.get("messages") or []))
    if not fold:
        return {}
    previous = state.get("summary") or ""
    try:
        reply = get_llm(EFFORT_FAST).invoke([
            SystemMessage(content=profile.system_prompt(SUMMARY_SYSTEM_PROMPT, state)),
            HumanMessage(content=build_summary_prompt(previous, fold)),
        ])
    except Exception as exc:
        logger.warning("summary not refreshed: %s", type(exc).__name__)
        return {}
    text = scope_mod.capped(_extract_text(reply))
    if not text:
        return {}
    folded = {id(r) for r in fold}
    return {"summary": text, "summary_log": [r for r in log if id(r) not in folded]}
