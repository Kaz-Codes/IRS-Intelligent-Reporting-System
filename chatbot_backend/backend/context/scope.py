import json
from typing import Any, Dict, List, Optional

from backend.metrics import registry
from backend.metrics.base import AD_HOC


HISTORY_MESSAGES = 6

SUMMARY_EVERY_TURNS = 4
SUMMARY_MAX_WORDS = 300

UNRECORDED_ROUTES = ("smalltalk", "preference")


def parts(turn_scope: Optional[dict]) -> List[Dict[str, Any]]:
    return list((turn_scope or {}).get("parts") or [])


def base_part(turn_scope: Optional[dict]) -> Dict[str, Any]:

    answered = parts(turn_scope)
    return dict(answered[-1]) if answered else {}


def _period_of(window: Optional[dict]) -> Dict[str, Any]:
    window = window or {}
    return {"token": window.get("token"), "start": window.get("start"), "end": window.get("end")}


def part_scope(snapshot: Dict[str, Any], period: Optional[dict], period_stated: bool,
               *, sql: str = "") -> Dict[str, Any]:

    scope = snapshot.get("scope") or {}
    metric = scope.get("metric")
    rendered = bool(snapshot.get("metric_rendered")) and registry.is_metric(metric)
    parameters = dict(scope.get("parameters") or {}) if rendered else {}
    codes = list(parameters.get("item_codes") or snapshot.get("item_codes") or [])
    out = {
        "question": snapshot.get("description", ""),
        "metric": metric if rendered else AD_HOC,
        "parameters": parameters,
        "item_codes": codes,
        "period": _period_of(period),
        "period_stated": bool(period_stated),
        "branch": parameters.get("branch") or snapshot.get("branch"),
        "grain": scope.get("grain") if rendered else None,
        "unit": scope.get("unit") if rendered else None,
        
        
        "row_count": scope.get("row_count") if rendered else snapshot.get("row_count", 0),
    }
    if rendered:
        out["rows_omitted"] = int(scope.get("rows_omitted") or 0)
    else:
        out["more_rows"] = bool(scope.get("more_rows"))
        out["sql"] = sql
    return out


def planner_json(turn_scope: Optional[dict]) -> str:


    answered = parts(turn_scope)
    if not answered:
        return ""
    shown = []
    for part in answered:
        period = part.get("period") or {}
        if not part.get("period_stated"):
            when: Any = "not stated"
        elif period.get("token") == "custom":
            when = {"from": period.get("start"), "to": period.get("end")}
        else:
            when = period.get("token")
        parameters = {k: v for k, v in (part.get("parameters") or {}).items()
                      if k not in ("item_codes", "period_start", "period_end")}
        entry = {
            "question": part.get("question", ""),
            "metric": part.get("metric", AD_HOC),
            "parameters": parameters,
            "item_codes": part.get("item_codes") or [],
            "period": when,
            "branch": part.get("branch"),
            "grain": part.get("grain"),
            "row_count": part.get("row_count"),
        }
        if part.get("rows_omitted"):
            entry["rows_omitted"] = part["rows_omitted"]
        if part.get("more_rows"):
            entry["more_rows"] = True
        shown.append(entry)
    return json.dumps({"question": (turn_scope or {}).get("question", ""), "parts": shown},
                      ensure_ascii=False, sort_keys=True, default=str)


def turn_record(state: Dict[str, Any], end: int) -> Optional[Dict[str, Any]]:


    route = state.get("route") or ""
    if route in UNRECORDED_ROUTES:
        return None
    record: Dict[str, Any] = {
        "end": end,
        "asked": state.get("user_query", ""),
        "question": state.get("turn_query", ""),
        "route": route,
    }
    if route == "clarify":
        record["clarification"] = state.get("clarification_question", "")
        record["options"] = list(state.get("clarification_options") or [])
    return record


def with_parts(record: Dict[str, Any], answered: List[Dict[str, Any]]) -> Dict[str, Any]:

    record = dict(record)
    record["answered"] = bool(answered)
    record["parts"] = [
        {"metric": p["metric"], "parameters": {k: v for k, v in p["parameters"].items()
                                               if k not in ("period_start", "period_end")},
         "item_codes": p["item_codes"], "period": p["period"] if p["period_stated"] else "not stated"}
        for p in answered
    ]
    return record


def older_than_window(log: List[Dict[str, Any]], message_count: int) -> List[Dict[str, Any]]:

    edge = message_count - HISTORY_MESSAGES
    return [r for r in log if r.get("end", 0) <= edge]


def summary_due(turn_count: int) -> bool:
    return turn_count > 0 and turn_count % SUMMARY_EVERY_TURNS == 0


def capped(text: str, limit: int = SUMMARY_MAX_WORDS) -> str:
    words = (text or "").split()
    return " ".join(words[:limit])


def record_line(record: Dict[str, Any]) -> str:

    shown = {k: v for k, v in record.items() if k != "end"}
    return json.dumps(shown, ensure_ascii=False, sort_keys=True, default=str)
