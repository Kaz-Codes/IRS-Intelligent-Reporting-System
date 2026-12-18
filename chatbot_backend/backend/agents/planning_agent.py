from datetime import date
from functools import lru_cache
from typing import Dict, List, Literal, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.agents.item_resolution_agent import _as_item_list, _we_asked_this
from backend.config import EFFORT_PLANNER, structured_llm
from backend.context import branches, clock, preferences, profile
from backend.context import entities as entities_mod
from backend.context import scope as scope_mod
from backend.metrics import registry
from backend.metrics.base import AD_HOC, BREAKDOWN_DIMENSIONS
from backend.observability import log_plan
from backend.prompts.planning_prompt import PLANNING_SYSTEM_PROMPT, build_planning_prompt
from backend.database import traces
from backend.state import fresh_turn


HISTORY_TURNS = scope_mod.HISTORY_MESSAGES


_BARE_GREETINGS = {
    "hi", "hey", "hello", "hiya", "yo", "hey there", "hi there",
    "thanks", "thank you", "ty", "cheers",
    "bye", "goodbye", "see ya", "ok", "okay", "cool", "great",
}


def _bare_greeting(text: str) -> bool:

    normalised = text.strip().lower().rstrip("!.? ")
    return normalised in _BARE_GREETINGS


class Subtask(BaseModel):
    description: str = Field(
        description=(
            "A standalone sub-question covering just this part - specific enough "
            "that a separate call, with no memory of the rest of the "
            "conversation, could act on it alone."
        )
    )
    intent: str = Field(
        description=(
            "This subtask's OWN standalone intent, in a few words - e.g. "
            "'forecast resin demand', never 'compare forecasted demand'. A "
            "subtask that was SPLIT apart from a multi-item question is "
            "answered entirely on its own; its intent must not carry a "
            "comparison/combination framing that only made sense for the "
            "original, whole question. Only a subtask that KEEPS multiple "
            "items together (see DECOMPOSITION) may legitimately have a "
            "comparison-shaped intent."
        ),
    )
    items: List[str] = Field(
        description=(
            "Item/material name(s) THIS subtask is about, one entry per item, "
            "never joined into a single combined string. Empty if this subtask "
            "names no specific item."
        ),
    )
    metric: Literal[(AD_HOC, *registry.names())] = Field(
        description=(
            "The catalogue metric that answers this subtask - see METRICS. "
            f"'{AD_HOC}' only when no metric answers it as asked."
        ),
    )


FOLLOW_UPS = ("new", "refine", "list", "breakdown")


CARRIED = ("items", "branch", "supplier", "customer", "department", "status",
           "order_type", "category", "movement_type", "requisition_type",
           "consignment_type", "mode_of_shipment", "top_n", "basis")


class PreferenceAsk(BaseModel):


    action: Literal["save", "list"] = Field(
        description=(
            "'save' when the user states how answers should be presented, or a "
            "standing instruction of any kind; 'list' when they ask what you "
            "remember about them."
        )
    )
    category: Optional[str] = Field(
        description=(
            "One of: number_format, units_currency, length, layout, tone - see "
            "PREFERENCES. Anything that would change which data is used or what "
            "a term means is 'data_scope'. Null for 'list'."
        ),
    )
    text: Optional[str] = Field(
        description=(
            "The instruction as one short imperative sentence in plain words, "
            "e.g. 'Give amounts in millions'. Null for 'list'."
        ),
    )


@lru_cache(maxsize=8)
def _planning_schema(branch_codes: Tuple[str, ...]):


    Entities = entities_mod.entities_model(branch_codes)

    class PlanningResult(BaseModel):


        rewritten_query: str = Field(
            description="The question rewritten to stand alone, with pronouns resolved."
        )
        route: Literal["data", "docs", "smalltalk", "clarify", "teach", "preference"] = Field(
            description="Which path this question should take."
        )
        intent: str = Field(description="Short phrase describing what the user wants.")
        domain: str = Field(description="Business domain the question belongs to.")
        entities: Entities = Field(
            description="Business entities named in the question. Only what was said.",
        )
        unknown_terms: List[str] = Field(
            description=(
                "Business words in the question that neither the company glossary nor "
                "the company profile defines. Item and material names are not terms. "
                "Empty when every term is documented."
            ),
        )
        subtasks: List[Subtask] = Field(
            description=(
                "The question decomposed into independent parts - see the "
                "DECOMPOSITION section. Never empty on the 'data' route, even for a "
                "question naming no item at all."
            ),
        )
        follow_up: Literal[FOLLOW_UPS] = Field(
            description=(
                "How this question relates to the previous answer - see FOLLOW-UPS. "
                "'refine', 'list' and 'breakdown' edit only the LAST answered question, "
                "the one whose scope is given as JSON. A reference to an earlier "
                "question ('going back to my first question', 'the figure you gave "
                "before that') is 'new': restate that question's metric and filters "
                "yourself, from the summary or the earlier turns, and set them in "
                "entities and the subtask. 'new' unless it builds on the last "
                "answered question's scope."
            ),
        )
        breakdown_by: Optional[Literal[BREAKDOWN_DIMENSIONS]] = Field(
            description=(
                "Only when follow_up is 'breakdown': what the previous answer is cut "
                "by ('by branch' is branch, 'per month' is month). 'other' for any "
                "dimension not listed, named in rewritten_query. Null otherwise."
            ),
        )
        clarification_question: Optional[str] = Field(
            description="Set only when route is 'clarify'; null otherwise.",
        )
        clarification_options: List[str] = Field(
            description=(
                "Tappable answer choices for the clarification, when there is a small "
                "fixed set (e.g. date-scope or Imports/Exports). Empty for free-text."
            ),
        )
        preference: Optional[PreferenceAsk] = Field(
            description="Set only when route is 'preference'; null otherwise.",
        )

    return PlanningResult


def planning_schema():

    return _planning_schema(entities_mod.branch_codes())


def __getattr__(name):
    
    if name == "PlanningResult":
        return planning_schema()
    raise AttributeError(name)


def _format_history(messages: List, limit: int = HISTORY_TURNS) -> str:

    recent = messages[-limit:] if messages else []
    lines = []
    for message in recent:
        role = "User" if message.type == "human" else "Assistant"
        lines.append(f"{role}: {message.content}")
    return "\n".join(lines)


_PERIOD_CLARIFY = (
    "Which dates should this cover? Please give a start date and an end date."
)


def _as_of(state: dict) -> date:

    frozen = state.get("as_of")
    return date.fromisoformat(frozen) if frozen else clock.today()


def _iso_date(text: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat(text.strip()) if text else None
    except ValueError:
        return None


def _resolve_period(named: dict, today: date) -> Optional[clock.Window]:


    try:
        return clock.resolve(
            named.get("period") or "all_time",
            _iso_date(named.get("period_start")),
            _iso_date(named.get("period_end")),
            today,
        )
    except ValueError:
        return None


def _earlier(state: dict, earlier_messages: int) -> str:


    blocks = []
    summary = (state.get("summary") or "").strip()
    if summary:
        blocks.append(f"Summary of earlier turns (written by the system):\n{summary}")
    pending = scope_mod.older_than_window(state.get("summary_log") or [], earlier_messages)
    if pending:
        blocks.append("Earlier turns not yet in the summary (one JSON record each):\n"
                      + "\n".join(scope_mod.record_line(r) for r in pending))
    return "\n\n".join(blocks)


def _continue_item_choice(pending: dict, prior_items: List[str], user_query: str,
                          today: date) -> dict:


    question = pending["question"]
    items = prior_items or [pending["item"]]
    named = {**entities_mod.blank(), **(pending.get("entities") or {}), "items": items}
    named.pop("item_code", None)
    metric = named.pop("metric", None) or AD_HOC
    intent = pending.get("intent") or ""
    subtasks = [{"description": question, "items": items, "intent": intent, "metric": metric}]
    log_plan(question, "data", subtasks)
    return {
        **fresh_turn(),
        "turn_date": today.isoformat(),
        "turn_query": question,
        "rewritten_query": question,
        "route": "data",
        "intent": intent,
        "domain": pending.get("domain") or "General",
        "entities": named,
        "period": pending.get("period") or clock.resolve("all_time", None, None, today).as_dict(),
        "period_stated": named.get("period") is not None,
        "unknown_terms": [],
        "subtasks": subtasks,
        "clarification_question": "",
        "clarification_options": [],
        "preference_request": {},
    }


def _dedup_union(lists: List[List[str]]) -> List[str]:

    seen: List[str] = []
    for items in lists:
        for name in items:
            if name not in seen:
                seen.append(name)
    return seen


def _same_items(a: List[str], b: List[str]) -> bool:
    return sorted({x.strip().casefold() for x in a}) == sorted({x.strip().casefold() for x in b})


def breakdown_metric(base: dict, breakdown_by: Optional[str]) -> str:


    name = base.get("metric")
    if registry.groups_by(name, breakdown_by):
        return name
    return registry.breakdown_sibling(name, breakdown_by) or AD_HOC


def mark_breakdown(subtasks: List[dict], base: dict, breakdown_by: Optional[str]) -> List[dict]:


    return [{**s, "metric": breakdown_metric(base, breakdown_by), "follow_up": "breakdown",
             "breakdown_by": breakdown_by} for s in subtasks]


def carry_scope(base: dict, follow_up: str, entities: dict, subtasks: List[dict],
                period: dict, breakdown_by: Optional[str] = None):


    if follow_up not in FOLLOW_UPS or follow_up == "new":
        return entities, subtasks, period, entities.get("period") is not None
    params = dict(base.get("parameters") or {})
    carried_codes = list(params.pop("item_codes", None) or [])
    carried_items = list(params.get("items") or [])
    new = {k: entities.get(k) for k in CARRIED if entities.get(k) not in (None, "", [])}

    merged = {**entities, **{k: v for k, v in params.items() if k in CARRIED}, **new}
    items_changed = "items" in new and not _same_items(new["items"], carried_items)
    codes = [] if items_changed else carried_codes
    items = list(new["items"]) if items_changed else carried_items
    merged["items"] = items

    stated = entities.get("period") is not None
    previous = base.get("period") or {}
    if not stated and base.get("period_stated") and previous.get("token"):
        period = {**period, **previous}
        merged["period"] = previous["token"]
        merged["period_start"] = previous.get("start") if previous["token"] == "custom" else None
        merged["period_end"] = previous.get("end") if previous["token"] == "custom" else None
        stated = True

    if follow_up == "breakdown":
        metric = breakdown_metric(base, breakdown_by)
        extra = {"breakdown_by": breakdown_by}
    else:
        metric, extra = base["metric"], {}
    out = [{**subtask, "metric": metric, "items": list(items), "item_codes": list(codes),
            "follow_up": follow_up, **extra} for subtask in subtasks]
    return merged, out, period, stated


def branch_override(question: str, entities: dict) -> dict:


    found = branches.resolve(question, branches.branch_names(), entities_mod.branch_codes(),
                             suppliers=branches.supplier_names())
    if not found:
        return {}
    return {"code": found["code"], "model_choice": entities.get("branch"),
            "named": found["named"]}


def record_branch_override(override: dict, config: Optional[dict] = None) -> None:

    traces.record_step("branch", override, config)


def planning_agent(state: dict) -> dict:


    pending = state.get("pending_preference") or {}
    kind = preferences.reply_kind(state.get("user_query", "")) if pending else None
    if kind:
        return _preference_reply(state, kind)
    return {**_plan(state), "pending_preference": {}}


def _preference_reply(state: dict, kind: str) -> dict:

    user_query = state.get("user_query", "")
    today = _as_of(state)
    log_plan(user_query, "preference", [])
    return {
        **fresh_turn(),
        "turn_date": today.isoformat(),
        "turn_query": user_query,
        "rewritten_query": user_query,
        "route": "preference",
        "intent": "answer to a preference proposal",
        "domain": "General",
        "entities": entities_mod.blank(),
        "period": clock.resolve("all_time", None, None, today).as_dict(),
        "subtasks": [],
        "clarification_question": "",
        "clarification_options": [],
        "preference_request": {"action": "confirm" if kind == "yes" else "dismiss"},
    }


def _plan(state: dict) -> dict:
    user_query = state.get("user_query", "")
    today = _as_of(state)
    no_period = clock.resolve("all_time", None, None, today).as_dict()

    
    earlier_messages = (state.get("messages") or [])[:-1]
    history = _format_history(earlier_messages)
    earlier = _earlier(state, len(earlier_messages))


    prior_items = entities_mod.items_of(state.get("entities"))
    asked_item = next(
        (name for name in prior_items if _we_asked_this(state, name)), None
    )
    answering_item_clarify = bool(asked_item and state.get("route") == "clarify")


    if not answering_item_clarify and _bare_greeting(user_query):
        log_plan(user_query, "smalltalk", [])
        return {
            **fresh_turn(),
            "turn_date": today.isoformat(),
            "turn_query": user_query,
            "rewritten_query": user_query,
            "route": "smalltalk",
            "intent": "greeting",
            "domain": "General",
            "entities": entities_mod.blank(),
            "subtasks": [],
            "clarification_question": "",
            "clarification_options": [],
        }


    pending = state.get("pending_item_choice") or {}
    if answering_item_clarify and pending.get("item") == asked_item and pending.get("question"):
        return _continue_item_choice(pending, prior_items, user_query, today)

    turn_scope = state.get("turn_scope") or {}
    base = scope_mod.base_part(turn_scope)
    try:
        llm = structured_llm(planning_schema(), effort=EFFORT_PLANNER)
        result = llm.invoke(
            [
                SystemMessage(content=profile.system_prompt(
                    PLANNING_SYSTEM_PROMPT, {**state, "turn_date": today.isoformat()},
                    glossary=True,
                )),
                HumanMessage(content=build_planning_prompt(
                    user_query, history, scope_mod.planner_json(turn_scope), earlier)),
            ]
        )
    except Exception as exc:
        
        
        fallback_items = prior_items if answering_item_clarify else []
        return {
            **fresh_turn(),
            "turn_date": today.isoformat(),
            "turn_query": user_query,
            "rewritten_query": user_query,
            "route": "data",
            "domain": "General",
            "entities": {**entities_mod.blank(), "items": fallback_items},
            "period": no_period,
            "subtasks": [{"description": user_query, "items": fallback_items,
                          "metric": AD_HOC}],
            
            
            "error": f"Planning failed: {exc}",
        }

    route = result.route
    final_rewritten = result.rewritten_query or user_query
    subtasks = [
        {
            "description": s.description or final_rewritten,
            "items": _as_item_list(s.items),
            "intent": s.intent or result.intent,
            "metric": s.metric if registry.is_metric(s.metric) else AD_HOC,
        }
        for s in result.subtasks
    ]


    entities = result.entities.model_dump()
    entities["items"] = _as_item_list(entities.get("items"))
    all_items = _dedup_union([st["items"] for st in subtasks])
    if all_items:
        entities["items"] = all_items


    override = branch_override(user_query, entities)
    if override:
        entities["branch"] = override["code"]
        record_branch_override(override)

    if answering_item_clarify:
        route = "data"
        current = entities["items"]
        if asked_item not in current:


            entities["items"] = [*current, asked_item] if current else prior_items
            subtasks.append({
                "description": final_rewritten,
                "items": [asked_item],
                "intent": result.intent,
                "metric": AD_HOC,
            })

    clarification_question = result.clarification_question or ""
    clarification_options = result.clarification_options if route == "clarify" else []


    period_stated = entities.get("period") is not None
    window = _resolve_period(entities, today)
    if window is not None:
        period = window.as_dict()
    elif route == "data":
        period = {}
        route = "clarify"
        clarification_question = _PERIOD_CLARIFY
        clarification_options = []
    else:
        period = no_period


    if route == "data" and not subtasks:
        subtasks = [{
            "description": final_rewritten,
            "items": list(entities["items"]),
            "intent": result.intent,
            "metric": AD_HOC,
        }]
    elif route != "data":
        subtasks = []


    follow_up = result.follow_up if result.follow_up in FOLLOW_UPS else "new"
    if route != "data" or not base:
        follow_up = "new"
    breakdown_by = result.breakdown_by if follow_up == "breakdown" else None
    if follow_up != "new" and registry.is_metric(base.get("metric")):
        entities, subtasks, period, period_stated = carry_scope(
            base, follow_up, entities, subtasks, period, breakdown_by)
    elif follow_up == "breakdown":
        subtasks = mark_breakdown(subtasks, base, breakdown_by)
    else:
        subtasks = [{**s, "follow_up": follow_up} for s in subtasks]

    preference_request = {}
    if route == "preference":
        ask = result.preference
        preference_request = (
            {"action": ask.action, "category": (ask.category or "").strip(),
             "text": ask.text or ""}
            if ask is not None else {"action": "save", "category": "", "text": ""}
        )

    log_plan(final_rewritten, route, subtasks)


    return {
        **fresh_turn(),
        "turn_date": today.isoformat(),
        "turn_query": final_rewritten,
        "rewritten_query": final_rewritten,
        "route": route,
        "intent": result.intent,
        "domain": result.domain,
        "entities": entities,
        "period": period,
        "period_stated": period_stated and route == "data",
        "follow_up": follow_up,
        "branch_override": override,
        
        
        "unknown_terms": [t.strip() for t in result.unknown_terms if t.strip()]
        if route == "data" else [],
        "subtasks": subtasks,
        "clarification_question": clarification_question,
        
        "clarification_options": clarification_options,
        "preference_request": preference_request,
    }
