import re
from typing import List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.config import EFFORT_FAST, structured_llm
from backend.context import entities as entities_mod
from backend.metrics import registry
from backend.context import profile
from backend.prompts.item_resolution_prompt import (
    ITEM_RESOLUTION_SYSTEM_PROMPT,
    build_item_resolution_prompt,
)
from backend.context import permissions
from backend.tools.postgres_tools import find_items_by_name, stock_branches

CHIP_LIMIT = 8  
LLM_CANDIDATE_LIMIT = 50  

_ALL_WORDS_RE = re.compile(r"\b(all|any|every|everything|both|entire)\b", re.IGNORECASE)


def _as_item_list(value) -> List[str]:


    if not value:
        return []
    if isinstance(value, str):
        value = [value]
    return [v.strip() for v in value if isinstance(v, str) and v.strip()]


class ItemSelection(BaseModel):
    resolved: bool = Field(
        description="True if the latest message already specifies which candidate item(s) are wanted."
    )
    all_of_them: bool = Field(
        description="True if the user wants every item with this name, not just a subset.",
    )
    item_codes: List[str] = Field(
        description="The selected item_code(s), copied exactly from the candidate list. Empty unless resolved and not all_of_them.",
    )


def _we_asked_this(state: dict, item_name: str) -> bool:


    messages = state.get("messages") or []
    if len(messages) < 2:
        return False
    prev = messages[-2]
    if getattr(prev, "type", "") != "ai":
        return False
    content = prev.content if isinstance(prev.content, str) else ""
    return f'named "{item_name}"'.lower() in content.lower()


def _deterministic_selection(
    user_query: str, candidates: List[dict]
) -> Optional[Tuple[bool, List[str]]]:

    text_lower = (user_query or "").lower()
    if not text_lower:
        return None
    if _ALL_WORDS_RE.search(text_lower):
        return True, []
    hits = [
        c["item_code"]
        for c in candidates
        if c.get("item_code") and c["item_code"].lower() in text_lower
    ]
    if hits:
        return False, hits
    return None


_DEAD_ITEM_RE = re.compile(r"\((?:deleted|old|obsolete)\)|\bdeleted\b", re.IGNORECASE)


def _tight(text: str) -> str:

    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _haystack(candidate: dict) -> str:
    
    
    return f"{candidate.get('item') or ''} {candidate.get('specs') or ''} {candidate.get('item_category') or ''}"


def _prefer_live(candidates: List[dict]) -> List[dict]:


    live = [c for c in candidates if not _DEAD_ITEM_RE.search(c.get("item") or "")]
    return live if live else candidates


def _best_matches(query: str, candidates: List[dict]) -> List[dict]:


    wanted = _tight(query)
    tokens = [t.lower() for t in re.split(r"[^0-9a-zA-Z]+", query or "") if t]

    exact, worded, loose = [], [], []
    for c in candidates:
        hay = _haystack(c)
        if wanted and _tight(hay) == wanted:
            exact.append(c)
            continue
        words = set(re.split(r"[^0-9a-z]+", hay.lower()))
        if tokens and all(t in words for t in tokens):
            worded.append(c)
        else:
            loose.append(c)

    return exact or worded or loose


def _matched_on_words(query: str, candidate: dict) -> bool:


    tokens = [t.lower() for t in re.split(r"[^0-9a-zA-Z]+", query or "") if t]
    if not tokens:
        return False

    hay = _haystack(candidate)


    if _tight(query) and _tight(hay) == _tight(query):
        return True

    words = set(re.split(r"[^0-9a-z]+", hay.lower()))
    return all(t in words for t in tokens)


def _pin_note(item_name: str, codes: List[str]) -> str:

    codes_list = ", ".join(f"'{c}'" for c in codes)
    return (
        f"The user selected these item_code value(s) for '{item_name}': {codes_list}. "
        f"Filter items.item_code IN ({codes_list}) using exactly this list - do not "
        "match by item name."
    )


def _auto_note(item_name: str, codes: List[str]) -> str:


    codes_list = ", ".join(f"'{c}'" for c in codes)
    return (
        f"'{item_name}' most closely matches item_code {codes_list} in the item "
        f"master, so treat that as the intended item. This was inferred from the "
        f"wording, NOT chosen by the user - if the question is about a category "
        f"or asks for a count across many items, ignore this and match by name "
        f"instead."
    )


_CATEGORY_DISTINCT_NAMES = 3


_AGGREGATE_RE = re.compile(
    r"\b(how many|number of|count of|list|which|what)\b[^?]*\b"
    r"(type|types|kind|kinds|variet\w+|categor\w+|different|distinct)\b"
    r"|\b(type|types|kind|kinds|variet\w+)\s+of\b",
    re.IGNORECASE,
)


def _is_aggregate_question(*texts: str) -> bool:
    return any(_AGGREGATE_RE.search(t or "") for t in texts)


_POSITION_RE = re.compile(
    r"\b(?:"
    r"stock|on hand|available|availability|inventory|balance"
    r"|cover|how long|runs? out|left"
    r"|consum\w+|issued?|issuance|usage|used|burn"
    r"|demand|requisition|pending|short|shortage|shortfall"
    r"|buy|purchase|order|reorder|procure|replenish"
    r"|status|position|situation|doing"
    r"|how much|how many"
    r")\b",
    re.IGNORECASE,
)


def _is_position_question(*texts: str) -> bool:
    return any(_POSITION_RE.search(t or "") for t in texts)


def _looks_like_category(query: str, candidates: List[dict]) -> bool:

    if len(candidates) < 2:
        return False

    wanted = _tight(query)
    names = {_tight(c.get("item") or "") for c in candidates}


    if wanted and names == {wanted}:
        return False

    return len(names) >= _CATEGORY_DISTINCT_NAMES


def _category_note(item_name: str) -> str:
    return (
        f"'{item_name}' is being used as a CATEGORY here, not as one specific "
        f"item - the phrase matches several unrelated item names. Do NOT filter "
        f"on a single item_code. Match by name across the columns named in the "
        f"business context (item master, and the free-text item columns on the "
        f"imports/exports/trucking tables), and remember the item master stores "
        f"the singular form, so search the singular stem as well as what the "
        f"user typed."
    )


_PIN_ALL_LIMIT = 300


def _all_note(item_name: str, codes: List[str]) -> str:


    if codes and len(codes) <= _PIN_ALL_LIMIT:
        codes_list = ", ".join(f"'{c}'" for c in codes)
        return (
            f"The user wants ALL {len(codes)} items matching '{item_name}'. Filter "
            f"items.item_code IN ({codes_list}) using exactly this list - do NOT "
            "match by item name, because the user's phrase may combine the item "
            "name with its spec, which are separate columns."
        )
    tokens = [t for t in re.split(r"[^0-9a-zA-Z]+", item_name or "") if t]
    predicate = " AND ".join(
        "(i.name ILIKE '%%%s%%' OR i.default_specification ILIKE '%%%s%%')" % (t, t)
        for t in tokens
    )
    return (
        f"The user wants every item matching '{item_name}' ({len(codes)} of them). "
        f"The phrase mixes the item NAME with its SPEC, which are separate columns, "
        f"so match each word against BOTH: {predicate}. Do not match the whole "
        "phrase against items.name alone - it will return nothing."
    )


def _position_note(item_name: str, codes=None) -> str:


    try:
        from sqlalchemy import text

        from backend.config import get_engine

        where, params = "", {}
        if codes:
            where = "WHERE item_code = ANY(:codes)"
            params["codes"] = list(codes)
        elif item_name:
            where = "WHERE item_name ~* :pat"
            params["pat"] = r"[[:<:]]" + re.escape(item_name.strip()) + r"s?[[:>:]]"
        else:
            return ""

        with get_engine().connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT item_code, item_name, available_qty, issued_qty_3m,
                           issued_since, data_through, days_of_cover,
                           open_demand_qty, open_requisitions, demand_statuses,
                           demand_overdue, earliest_required_date,
                           incoming_qty, earliest_eta, incoming_statuses,
                           suggested_buy_qty, rank
                    FROM v_item_demand_picture
                    {where}
                    ORDER BY available_qty DESC NULLS LAST
                    LIMIT 6
                    """
                ),
                params,
            ).mappings().all()
    except Exception:
        return ""

    if not rows:
        return ""

    lines = [
        f"STANDING POSITION for '{item_name}' - state these BESIDE the answer to "
        f"the question that was actually asked, in the lens each belongs to. Do "
        f"NOT let them replace that answer, and do not repeat them as a table:",
    ]
    for r in rows:
        bits = [f"  {r['item_name']} ({r['item_code']})"]
        bits.append(f"    stock now: {r['available_qty']}")
        if r["issued_qty_3m"] is not None:
            bits.append(
                f"    issued since {r['issued_since']}: {r['issued_qty_3m']}"
                f" (issuance data runs to {r['data_through']})"
            )
        bits.append(
            f"    days of cover: {r['days_of_cover'] if r['days_of_cover'] is not None else 'not measurable - no issues in 3 months'}"
        )
        if r["open_demand_qty"]:
            over = " OVERDUE" if r["demand_overdue"] else ""
            bits.append(
                f"    open demand: {r['open_demand_qty']} across "
                f"{r['open_requisitions']} requisition(s) [{r['demand_statuses']}]"
                f" required by {r['earliest_required_date']}{over}"
            )
        else:
            bits.append("    open demand: none")
        if r["incoming_qty"]:
            bits.append(
                f"    inbound: {r['incoming_qty']} , earliest ETA "
                f"{r['earliest_eta']} [{r['incoming_statuses']}]"
            )
        else:
            bits.append("    inbound: nothing on the way")
        bits.append(
            f"    shortfall to buy: {r['suggested_buy_qty']}"
            " (committed demand only, no safety stock is set)"
        )
        if r["rank"]:
            bits.append(f"    ABC rank: {r['rank']}")
        lines.append("\n".join(bits))
    return "\n".join(lines)


def position_note_for(user, item_name: str, codes=None) -> str:


    if not permissions.holds(user, permissions.INVENTORY, permissions.IMPORTS):
        return ""
    return _position_note(item_name, codes)


def branches_for(user, codes) -> dict:


    if not permissions.holds(user, permissions.INVENTORY):
        return {}
    return stock_branches(codes)


def _with_position(notes, item_name, codes=None, *, state=None):


    note = position_note_for(permissions.from_state(state or {}), item_name, codes)
    return [*notes, note] if note else list(notes)


def _same_name(text: Optional[str]) -> str:
    return (text or "").strip().casefold()


def _identical_name_group(item_name: str, candidates: List[dict]) -> List[dict]:


    if len(candidates) < 2:
        return []
    wanted = _same_name(item_name)
    exact = [c for c in candidates if _same_name(c.get("item")) == wanted]
    if len(exact) >= 2:
        return exact
    if len({_same_name(c.get("item")) for c in candidates}) == 1:
        return list(candidates)
    return []


def _wants_all(item_name: str, *texts: str) -> bool:


    words = [w for w in re.split(r"[^0-9a-zA-Z]+", item_name or "") if w]
    if not words:
        return False
    pattern = re.compile(
        r"\b(?:all|every|both|each)\b(?:\W+\w+){0,3}?\W+" + re.escape(words[0]),
        re.IGNORECASE,
    )
    return any(pattern.search(t or "") for t in texts)


def _pending_choice(item_name: str, state: dict) -> dict:

    named = {k: v for k, v in (state.get("entities") or {}).items() if k != "item_code"}
    return {
        "item": item_name,
        "question": state.get("turn_query") or state.get("rewritten_query")
        or state.get("user_query", ""),
        "intent": state.get("intent", ""),
        "domain": state.get("domain", ""),
        "entities": named,
        "period": state.get("period") or {},
    }


_DISTINGUISHING = ("specs", "item_category", "uom", "branches")


def _distinguishing_parts(row: dict, keys) -> List[str]:
    parts = []
    for key in keys:
        if key == "specs":
            parts.append(row.get("specs") or "no spec")
        elif key == "item_category":
            parts.append(f"category {row.get('item_category') or 'none'}")
        elif key == "uom":
            parts.append(f"unit {row.get('uom') or 'none'}")
        elif key == "branches" and row.get("branches"):
            parts.append("held at " + ", ".join(row["branches"]))
    return parts


def _duplicate_clarify(item_name: str, group: List[dict], state: dict) -> dict:


    codes = sorted(c["item_code"] for c in group)
    held = branches_for(permissions.from_state(state), codes)
    rows = [
        {**c, "branches": list(held.get(c["item_code"]) or [])}
        for c in sorted(group, key=lambda c: c["item_code"])
    ]

    def signature(row, key):
        return tuple(row["branches"]) if key == "branches" else _same_name(row.get(key))

    differing = [k for k in _DISTINGUISHING if len({signature(r, k) for r in rows}) > 1]
    keys = differing or list(_DISTINGUISHING)

    lines = [f'I found {len(rows)} items named "{item_name}" in the item master, '
             "under different item codes. Which one do you mean?"]
    for row in rows:
        parts = _distinguishing_parts(row, keys)
        lines.append(f"- {row['item_code']}" + (": " + "; ".join(parts) if parts else ""))
    if not differing:
        lines.append("The item master records nothing else that tells them apart.")
    lines.append('Reply with the item code, or say "all of them".')

    table = [{**r, "branches": ", ".join(r["branches"])} for r in rows]
    return {
        "route": "clarify",
        "clarification_question": "\n".join(lines),
        "clarification_options": codes + ["All of them"],
        "columns": list(table[0].keys()),
        "retrieved_data": table,
        "row_count": len(table),
        "truncated": False,
        "pending_item_choice": _pending_choice(item_name, state),
    }


def _reply_selection(item_name: str, candidates: List[dict], state: dict,
                     truncated: bool) -> Optional[Tuple[bool, List[str]]]:


    if not _we_asked_this(state, item_name):
        return None
    valid_codes = {c["item_code"] for c in candidates}
    user_query = state.get("user_query", "")
    selection = _deterministic_selection(user_query, candidates)
    if selection is not None:
        return selection
    result = None
    try:
        llm = structured_llm(ItemSelection, effort=EFFORT_FAST)
        result = llm.invoke(
            [
                SystemMessage(content=profile.system_prompt(ITEM_RESOLUTION_SYSTEM_PROMPT, state)),
                HumanMessage(
                    content=build_item_resolution_prompt(
                        item_name,
                        candidates[:LLM_CANDIDATE_LIMIT],
                        user_query,
                        state.get("rewritten_query", ""),
                        truncated,
                    )
                ),
            ]
        )
    except Exception:
        pass
    if result and result.resolved:
        if result.all_of_them:
            return True, []
        codes = [c for c in result.item_codes if c in valid_codes]
        if codes:
            return False, codes
    return None


def _selected(item_name: str, candidates: List[dict], selection,
              state: Optional[dict] = None) -> Optional[dict]:

    all_of_them, codes = selection
    if all_of_them:
        codes_sorted = sorted({c["item_code"] for c in candidates})
        return {
            "notes": _with_position([_all_note(item_name, codes_sorted)], item_name,
                                    codes_sorted, state=state),
            "codes": codes_sorted,
        }
    if codes:
        return {
            "notes": _with_position([_pin_note(item_name, codes)], item_name, codes,
                                    state=state),
            "codes": codes,
        }
    return None


def _resolve_item_name(item_name: str, state: dict) -> dict:


    lookup = find_items_by_name(item_name)
    candidates = lookup["rows"]
    truncated = lookup["truncated"]


    if not truncated:
        candidates = _prefer_live(candidates)


    group = [] if truncated else _identical_name_group(item_name, candidates)
    if len(group) >= 2:
        if _wants_all(item_name, state.get("user_query", ""), state.get("rewritten_query", "")):
            return _selected(item_name, group, (True, []), state)
        selection = _reply_selection(item_name, group, state, truncated)
        picked = _selected(item_name, group, selection, state) if selection else None
        if picked:
            return picked
        return {"clarify": _duplicate_clarify(item_name, group, state)}

    if len(candidates) <= 1 and not truncated:
        if candidates:
            code = candidates[0]["item_code"]
            return {
                "notes": [
                    f"'{item_name}' refers to item_code = '{code}' in the items "
                    "table - filter on this exact item_code, not a name match."
                ],
                "codes": [code],
            }
        return {"notes": [], "codes": []}


    if not truncated and _looks_like_category(item_name, candidates):
        return {"notes": _with_position([_category_note(item_name)], item_name, state=state),
                "codes": []}


    if not truncated:
        best = _best_matches(item_name, candidates)


        if len(best) == 1 and _matched_on_words(item_name, best[0]):
            code = best[0]["item_code"]
            return {
                
                
                "notes": _with_position([_auto_note(item_name, [code])], item_name, [code],
                                        state=state),
                "codes": [code],
            }
        
        
        if best and len(best) < len(candidates):
            candidates = best

    valid_codes = {c["item_code"] for c in candidates}

    selection = _reply_selection(item_name, candidates, state, truncated)
    picked = _selected(item_name, candidates, selection, state) if selection else None
    if picked:
        return picked


    if _is_position_question(
        state.get("rewritten_query", ""), state.get("user_query", "")
    ):
        return {
            "notes": [
                _all_note(item_name, sorted(valid_codes)),
                (
                    f'"{item_name}" matches {len(candidates)} item codes. This is '
                    f"a stock-position question, so answer for ALL of them - one "
                    f"row each - rather than picking one. Say in the answer that "
                    f"several variants matched, and give the figures per variant "
                    f"so the user can see which one they meant."
                ),
            ],


            "codes": sorted(valid_codes),
        }


    columns = list(candidates[0].keys())
    show_chips = len(candidates) <= CHIP_LIMIT
    options = ([c["item_code"] for c in candidates] if show_chips else []) + ["All of them"]

    count_desc = f"{len(candidates)}{'+' if truncated else ''}"
    ask = (
        "tap the one you want, describe a few, or say \"all of them\""
        if show_chips
        else "reply with the item_code (or a distinguishing spec/material), a few of them, or say \"all of them\""
    )
    question = (
        f'I found {count_desc} different items named "{item_name}"'
        + (f" (showing the first {len(candidates)})" if truncated else "")
        + f" — see the table below for their specs. Which do you want: {ask}?"
    )

    return {
        "clarify": {
            "route": "clarify",
            "clarification_question": question,
            "clarification_options": options,
            "columns": columns,
            "retrieved_data": candidates,
            "row_count": len(candidates),
            "truncated": truncated,
            "pending_item_choice": _pending_choice(item_name, state),
        }
    }


def item_resolution_agent(state: dict) -> dict:
    if state.get("route") != "data":
        return {}

    entities = state.get("entities") or {}
    if entities.get("item_code") or state.get("item_codes"):
        
        
        return {}


    metric = entities.get("metric")
    if registry.is_metric(metric) and not registry.get(metric).takes_items:
        return {}

    item_names = entities_mod.items_of(entities)
    if not item_names:
        return {}


    if _is_aggregate_question(
        state.get("rewritten_query", ""),
        state.get("user_query", ""),
        state.get("intent", ""),
    ):
        notes: List[str] = []
        for item_name in item_names:
            notes = _with_position([*notes, _category_note(item_name)], item_name, state=state)
        return {"item_context": notes}


    all_notes: List[str] = []
    all_codes: List[str] = []
    for item_name in item_names:
        outcome = _resolve_item_name(item_name, state)
        if "clarify" in outcome:
            return outcome["clarify"]
        all_notes.extend(outcome["notes"])
        all_codes.extend(outcome["codes"])

    
    updates: dict = {"item_context": all_notes, "item_codes": sorted(set(all_codes))}


    if len(item_names) == 1 and len(all_codes) == 1:
        updates["entities"] = {**entities, "item_code": all_codes[0]}
    return updates
