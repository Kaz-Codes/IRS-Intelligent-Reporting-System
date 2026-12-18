from backend.metrics import render
from backend.metrics.base import AD_HOC


def render_metric(state: dict) -> dict:
    entities = state.get("entities") or {}
    name = entities.get("metric")
    
    part = state.get("current_subtask") or {}
    breakdown_by = part.get("breakdown_by") if part.get("follow_up") == "breakdown" else None
    try:
        out = render.render(name, entities, state.get("item_codes") or [], state.get("period"),
                            breakdown_by=breakdown_by)
    except render.MetricDeclined as exc:
        return {
            "metric_rendered": False,
            "scope": {"metric": AD_HOC, "fallback_from": name, "fallback_reason": str(exc)},
        }

    if out.clarify:
        return {
            "route": "clarify",
            "clarification_question": out.clarify["question"],
            "clarification_options": out.clarify["options"],
            "scope": out.scope,
        }

    return {
        "sql": out.sql,
        "sql_params": out.params,
        "metric_rendered": True,
        "scope": out.scope,
        "sql_explanation": f"Catalogue metric {name}: {out.scope['definition']}",
        "tables_used": [],
        "limit_is_user_requested": "top_n" in out.params,
        "sql_error": "",
    }


def route_after_render(state: dict) -> str:

    if state.get("route") == "clarify":
        return "respond"
    if state.get("metric_rendered"):
        return "execute_sql"
    return "knowledge" if state.get("unknown_terms") else "generate_sql"
