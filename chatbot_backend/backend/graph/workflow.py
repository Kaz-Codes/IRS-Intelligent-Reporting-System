from langgraph.graph import END, StateGraph

from backend.agents.analytics_agent import analytics_agent, forecast_agent
from backend.agents.compute_agent import compute_agent
from backend.agents.context_agent import context_agent
from backend.agents.item_resolution_agent import item_resolution_agent
from backend.agents.knowledge_agent import knowledge_agent
from backend.agents.learn_agent import learn_agent
from backend.agents.metric_agent import render_metric, route_after_render
from backend.agents.planning_agent import planning_agent
from backend.agents.preference_agent import preference_agent
from backend.agents.rag_agent import rag_agent
from backend.agents.response_agent import response_agent
from backend.agents.scope_agent import remember, route_after_remember, summarise
from backend.context import permissions
from backend.agents.sql_agent import execute_sql, generate_sql
from backend.config import SQL_MAX_RETRIES
from backend.observability import log_plan_complete, log_subtask_done, log_subtask_start
from backend.metrics import registry
from backend.metrics import render as render_lib
from backend.metrics.base import AD_HOC
from backend.state import ChatState, fresh_subtask
from backend.tools import query_cache


def dispatch_subtask(state: ChatState) -> dict:


    subtasks = list(state.get("subtasks") or [])
    if not subtasks:
        done = len(state.get("subtask_results") or [])
        if done:
            log_plan_complete(done)
        return {"current_subtask": {}}

    next_subtask, remaining = subtasks[0], subtasks[1:]
    subtask_items = next_subtask.get("items") or []

    turn_entities = dict(state.get("entities") or {})
    turn_entities.pop("item_code", None)
    turn_entities.pop("item", None)  
    if len(subtask_items) < 2:
        turn_entities["comparison"] = None
    
    metric = next_subtask.get("metric")
    entities = {**turn_entities, "items": subtask_items,
                "metric": metric if registry.is_metric(metric) else AD_HOC}
    item_codes = list(next_subtask.get("item_codes") or [])

    total = len(state.get("subtask_results") or []) + len(subtasks)
    index = len(state.get("subtask_results") or []) + 1
    turn_fields = {
        "subtasks": remaining,
        "current_subtask": next_subtask,
        "rewritten_query": next_subtask.get("description") or state.get("turn_query", ""),
        "intent": next_subtask.get("intent") or state.get("intent", ""),
    }


    if registry.is_metric(metric):
        denied = permissions.metric_refusal(permissions.from_state(state), metric)
        if denied:
            log_subtask_start(index, total, next_subtask)
            return {**fresh_subtask(), **turn_fields, "item_codes": item_codes,
                    "entities": {**turn_entities, "items": subtask_items, "metric": metric},
                    "permission_denied": denied}

    
    entities = render_lib.drop_unnamed_issuance_status(entities, state.get("user_query", ""))


    fallback = {}
    if registry.is_metric(metric):
        unapplied = render_lib.unapplied_filters(metric, entities, item_codes,
                                                 state.get("period"))
        if unapplied:
            entities["metric"] = AD_HOC
            fallback = {"scope": {"metric": AD_HOC, "fallback_from": metric,
                                  "fallback_reason": render_lib.declined_reason(
                                      metric, unapplied)}}
        else:
            entities = {**render_lib.kept_entities(metric, entities), "metric": metric}

    log_subtask_start(index, total, next_subtask)

    return {
        **fresh_subtask(),
        **turn_fields,
        "entities": entities,
        
        "item_codes": item_codes,
        **fallback,
    }


def route_after_dispatch(state: ChatState) -> str:

    if not state.get("current_subtask"):
        return "respond"
    return "collect_subtask_result" if state.get("permission_denied") else "resolve_item"


def collect_subtask_result(state: ChatState) -> dict:


    subtask = state.get("current_subtask") or {}
    snapshot = {
        "description": subtask.get("description", ""),
        "items": subtask.get("items", []),
        "follow_up": subtask.get("follow_up", "new"),
        "breakdown_by": subtask.get("breakdown_by"),
        "planned_metric": subtask.get("metric") or AD_HOC,
        "sql": state.get("sql", ""),
        "sql_explanation": state.get("sql_explanation", ""),
        "sql_error": state.get("sql_error", ""),
        "retrieved_data": state.get("retrieved_data", []),
        "columns": state.get("columns", []),
        "row_count": state.get("row_count", 0),
        "truncated": state.get("truncated", False),
        "item_context": state.get("item_context", []),
        "context": state.get("context", []),
        "analysis_type": state.get("analysis_type", ""),
        "focus_points": state.get("focus_points", []),
        "charts": state.get("charts", []),
        "forecast_result": state.get("forecast_result", {}),
        "forecast_skipped_reason": state.get("forecast_skipped_reason", ""),
        "reorder_result": state.get("reorder_result", {}),
        "computation_result": state.get("computation_result"),
        "computation_explanation": state.get("computation_explanation", ""),
        "computation_error": state.get("computation_error", ""),
        "error": state.get("error", ""),
        
        "permission_denied": state.get("permission_denied", ""),
        "sql_params": state.get("sql_params", {}),
        "metric_rendered": state.get("metric_rendered", False),
        "scope": state.get("scope", {}),
        "facts": state.get("facts", {}),
        "item_codes": state.get("item_codes", []),
        "branch": (state.get("entities") or {}).get("branch"),
        
        
        "cache_candidate": (None if state.get("permission_denied")
                            else query_cache.candidate(state)),
    }
    results = [*(state.get("subtask_results") or []), snapshot]
    total = len(results) + len(state.get("subtasks") or [])
    log_subtask_done(len(results), total, snapshot)
    return {"subtask_results": results}


def route_after_planning(state: ChatState) -> str:

    route = state.get("route", "data")

    if route == "docs":
        return "retrieve_docs"
    if route == "teach":
        return "learn"
    if route == "preference":
        return "preference"
    if route == "clarify":
        return "respond"
    if state.get("error"):
        
        
        return "respond"
    if route == "smalltalk":


        return "context"


    return "dispatch_subtask"


def route_after_item_resolution(state: ChatState) -> str:

    if state.get("route") == "clarify":
        return "respond"
    return "context"


def route_after_context(state: ChatState) -> str:


    if state.get("route") == "smalltalk":
        return "respond"
    if registry.is_metric((state.get("entities") or {}).get("metric")):
        return "render_metric"
    return "knowledge" if state.get("unknown_terms") else "generate_sql"


def route_after_knowledge(state: ChatState) -> str:

    if state.get("route") == "clarify":
        return "respond"
    return "generate_sql"


def route_after_execution(state: ChatState) -> str:

    if state.get("permission_denied"):
        
        return "collect_subtask_result"

    if state.get("error"):


        return "collect_subtask_result"

    if state.get("sql_error"):
        
        
        if state.get("metric_rendered"):
            return "collect_subtask_result"
        if state.get("sql_attempts", 0) <= SQL_MAX_RETRIES:
            return "generate_sql"
        return "collect_subtask_result"


    if state.get("zero_row_hint"):
        return "generate_sql"

    return "analyze"


def route_after_analysis(state: ChatState) -> str:


    if state.get("forecast_needed") or (state.get("forecast_spec") or {}).get("reorder_analysis"):
        return "forecast"
    if state.get("needs_computation"):
        return "compute"
    return "collect_subtask_result"


def build_graph(checkpointer=None):


    workflow = StateGraph(ChatState)

    workflow.add_node("plan", planning_agent)
    workflow.add_node("dispatch_subtask", dispatch_subtask)
    workflow.add_node("resolve_item", item_resolution_agent)
    workflow.add_node("context", context_agent)
    workflow.add_node("knowledge", knowledge_agent)
    workflow.add_node("render_metric", render_metric)
    workflow.add_node("generate_sql", generate_sql)
    workflow.add_node("execute_sql", execute_sql)
    workflow.add_node("analyze", analytics_agent)
    workflow.add_node("forecast", forecast_agent)
    workflow.add_node("compute", compute_agent)
    workflow.add_node("collect_subtask_result", collect_subtask_result)
    workflow.add_node("retrieve_docs", rag_agent)
    workflow.add_node("learn", learn_agent)
    workflow.add_node("preference", preference_agent)
    workflow.add_node("respond", response_agent)
    workflow.add_node("remember", remember)
    workflow.add_node("summarise", summarise)

    workflow.set_entry_point("plan")

    workflow.add_conditional_edges(
        "plan",
        route_after_planning,
        {
            "context": "context",
            "dispatch_subtask": "dispatch_subtask",
            "retrieve_docs": "retrieve_docs",
            "learn": "learn",
            "preference": "preference",
            "respond": "respond",
        },
    )

    workflow.add_edge("learn", "respond")
    workflow.add_edge("preference", "respond")

    workflow.add_conditional_edges(
        "dispatch_subtask",
        route_after_dispatch,
        {"resolve_item": "resolve_item", "respond": "respond",
         "collect_subtask_result": "collect_subtask_result"},
    )

    workflow.add_conditional_edges(
        "resolve_item",
        route_after_item_resolution,
        {"respond": "respond", "context": "context"},
    )

    workflow.add_conditional_edges(
        "context",
        route_after_context,
        {"generate_sql": "generate_sql", "knowledge": "knowledge", "respond": "respond",
         "render_metric": "render_metric"},
    )

    workflow.add_conditional_edges(
        "render_metric",
        route_after_render,
        {"execute_sql": "execute_sql", "respond": "respond",
         "knowledge": "knowledge", "generate_sql": "generate_sql"},
    )

    workflow.add_conditional_edges(
        "knowledge",
        route_after_knowledge,
        {"respond": "respond", "generate_sql": "generate_sql"},
    )
    workflow.add_edge("generate_sql", "execute_sql")

    workflow.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {
            "generate_sql": "generate_sql",
            "analyze": "analyze",
            "collect_subtask_result": "collect_subtask_result",
        },
    )

    workflow.add_conditional_edges(
        "analyze",
        route_after_analysis,
        {
            "forecast": "forecast",
            "compute": "compute",
            "collect_subtask_result": "collect_subtask_result",
        },
    )

    workflow.add_edge("forecast", "collect_subtask_result")
    workflow.add_edge("compute", "collect_subtask_result")
    workflow.add_edge("collect_subtask_result", "dispatch_subtask")
    workflow.add_edge("retrieve_docs", "respond")
    workflow.add_edge("respond", "remember")
    workflow.add_conditional_edges(
        "remember", route_after_remember, {"summarise": "summarise", END: END},
    )
    workflow.add_edge("summarise", END)

    return workflow.compile(checkpointer=checkpointer)


graph = build_graph()
