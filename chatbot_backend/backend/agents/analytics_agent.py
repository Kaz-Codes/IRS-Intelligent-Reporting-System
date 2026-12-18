from decimal import Decimal
from typing import List, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.config import EFFORT_FAST, ENABLE_COMPUTE, structured_llm
from backend.context import profile
from backend.prompts.analytics_prompt import (
    ANALYTICS_SYSTEM_PROMPT,
    build_analytics_prompt,
)
from backend.tools import forecast_tools, stats
from backend.context import permissions
from backend.tools.postgres_tools import get_purchase_history, get_reorder_inputs


def reorder_inputs_for(user, item_code: str, branch: str) -> dict:


    if not permissions.holds(user, permissions.INVENTORY, permissions.PURCHASES):
        return {"item_code": item_code, "available_qty": None, "lead_time_days": None,
                "safety_days": None, "uom": None, "branches": []}
    return get_reorder_inputs(item_code, branch=branch)


def purchase_history_for(user, item_code: str) -> list:

    if not permissions.holds(user, permissions.PURCHASES):
        return []
    return get_purchase_history(item_code)


DEFAULT_PERIODS_AHEAD = 3


class ChartSpec(BaseModel):
    type: Literal["bar", "line", "pie"] = Field(description="Chart type.")
    x: str = Field(description="Category/time column (x-axis, or pie labels).")
    y: List[str] = Field(
        description="Numeric column(s) to plot - one for pie, one or more for bar/line, all on a COMPARABLE scale."
    )
    title: Optional[str] = Field(description="Short chart title; null for none.")


class AnalyticsDecision(BaseModel):
    analysis_type: Literal[
        "reporting", "aggregation", "trend", "forecast", "recommendation"
    ] = Field(description="What kind of analysis the answer needs.")
    forecast_needed: bool = Field(
        description="True only for a forward-looking question over a real time series."
    )
    period_column: Optional[str] = Field(
        description="Date/period column to forecast over; null when not forecasting."
    )
    value_column: Optional[str] = Field(
        description="Numeric column to project; null when not forecasting."
    )
    periods_ahead: Optional[int] = Field(
        description=f"How many periods to project; null means {DEFAULT_PERIODS_AHEAD}."
    )
    reorder_analysis: bool = Field(
        description=(
            "True when the user is asking WHEN to buy / reorder / replenish an "
            "item, or when it will run out or hit its reorder level - a question "
            "about TIMING, not just how much will be consumed. Requires a "
            "consumption series for a specific item."
        ),
    )
    needs_computation: bool = Field(description=stats.computation_rule())
    computation_task: Optional[str] = Field(
        description="If needs_computation, one line describing what to compute from the rows.",
    )
    charts: List["ChartSpec"] = Field(
        description=(
            "Zero or more charts to draw from the rows. Empty unless the user "
            "explicitly asked for a chart/graph/plot. Use SEPARATE charts for "
            "measures on different scales - never one chart mixing them. See the "
            "chart rules."
        ),
    )
    focus_points: List[str] = Field(
        description="Up to three concrete things the answer should call out.",
    )


_ANALYTICS_TRIGGER_WORDS = (
    "forecast", "predict", "project", "expect", "future", "next month",
    "next quarter", "next year", "trend", "run out", "stockout", "reorder",
    "replenish", "when will", "when should", "when do", "chart", "graph",
    "plot", "visuali", "correlat", "distribution", "variability", "compare",
    "recommend", "should we", "why",
)
_TRIVIAL_ROW_COUNT = 3


def _analytics_is_trivial(question: str, rows: list) -> bool:


    if len(rows) > _TRIVIAL_ROW_COUNT:
        return False
    lowered = (question or "").lower()
    return not any(word in lowered for word in _ANALYTICS_TRIGGER_WORDS)


def analytics_agent(state: dict) -> dict:
    rows = state.get("retrieved_data") or []

    
    if not rows:
        return {"analysis_type": "reporting", "forecast_needed": False}

    question = state.get("rewritten_query") or state.get("user_query", "")
    columns = state.get("columns") or list(rows[0].keys())

    predicted = state.get("predicted_analysis") or {}
    if predicted:


        try:
            result = AnalyticsDecision(**predicted)
        except Exception:
            predicted = {}

    if not predicted:


        if _analytics_is_trivial(question, rows):
            return {
                "analysis_type": "reporting",
                "forecast_needed": False,
                "needs_computation": False,
                "charts": [],
            }

        try:
            llm = structured_llm(AnalyticsDecision, effort=EFFORT_FAST)
            result = llm.invoke(
                [
                    SystemMessage(content=profile.system_prompt(ANALYTICS_SYSTEM_PROMPT, state)),
                    HumanMessage(
                        content=build_analytics_prompt(
                            question, columns, rows, state.get("row_count", len(rows))
                        )
                    ),
                ]
            )
        except Exception:
            
            return {"analysis_type": "reporting", "forecast_needed": False}


    skipped_reason = ""
    needs_forecast = result.forecast_needed
    period_column = result.period_column
    value_column = result.value_column
    requested_periods = max(1, result.periods_ahead or DEFAULT_PERIODS_AHEAD)
    effective_periods = min(requested_periods, 24)
    periods_note = ""

    if needs_forecast and (period_column not in columns or value_column not in columns):


        inferred_period = _infer_period_column(rows)
        inferred_value = _infer_value_column(rows, inferred_period)
        if inferred_period and inferred_value:
            period_column, value_column = inferred_period, inferred_value
        else:
            needs_forecast = False
            skipped_reason = "The query did not return a usable time series."

    if needs_forecast:
        distinct_periods = {
            row.get(period_column)
            for row in rows
            if row.get(period_column) is not None
        }
        if len(distinct_periods) < forecast_tools.MIN_POINTS:
            needs_forecast = False
            skipped_reason = (
                f"Only {len(distinct_periods)} period(s) of history are "
                f"available; at least {forecast_tools.MIN_POINTS} are needed "
                "to project a trend."
            )
        else:


            period_cap = max(3, min(24, len(distinct_periods) // 2))
            effective_periods = min(requested_periods, period_cap)
            if effective_periods < requested_periods:
                periods_note = (
                    f"You asked for {requested_periods} periods ahead, but "
                    f"only {effective_periods} are projected here - only "
                    f"{len(distinct_periods)} periods of history are "
                    "available, and forecasting much further than that "
                    "would not be reliable."
                )


    needs_computation = bool(
        ENABLE_COMPUTE and result.needs_computation and not needs_forecast
    )


    charts = []
    for spec in (result.charts or [])[:4]:
        valid = _validate_chart(spec, columns, rows)
        if valid:
            charts.append(valid)

    focus_points = list(result.focus_points or [])
    if periods_note:
        focus_points.append(periods_note)

    return {
        "analysis_type": result.analysis_type,
        "focus_points": focus_points,
        "forecast_needed": needs_forecast,
        "forecast_skipped_reason": skipped_reason,
        "forecast_spec": {
            "period_column": period_column,
            "value_column": value_column,
            "periods_ahead": effective_periods,


            "reorder_analysis": bool(result.reorder_analysis),
        },
        "needs_computation": needs_computation,
        "computation_task": result.computation_task or "",
        "charts": charts,
    }


def _is_plottable(column: str, rows: list) -> bool:


    for row in rows:
        value = row.get(column)
        if value is None:
            continue
        return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
    return False  


def _validate_chart(spec, columns, rows=()) -> dict:

    if spec.type not in ("bar", "line", "pie") or not spec.x or not spec.y:
        return {}
    if spec.x not in columns:
        return {}
    series = [col for col in spec.y if col in columns]
    
    if rows:
        series = [col for col in series if _is_plottable(col, rows)]
    if not series:
        return {}
    
    if spec.type == "pie":
        series = series[:1]
    return {
        "type": spec.type,
        "x": spec.x,
        "y": series,
        "title": spec.title or "",
    }


def forecast_agent(state: dict) -> dict:
    spec = state.get("forecast_spec") or {}
    rows = state.get("retrieved_data") or []

    result = forecast_tools.forecast(
        rows=rows,
        period_column=spec.get("period_column", ""),
        value_column=spec.get("value_column", ""),
        periods_ahead=spec.get("periods_ahead") or DEFAULT_PERIODS_AHEAD,
    )

    out = {"forecast_result": result}


    if spec.get("reorder_analysis"):
        reorder = _reorder_for_item(state, rows, spec)
        if reorder:
            out["reorder_result"] = reorder


    if result.get("ok") and state.get("charts"):
        chart = _build_forecast_chart(rows, spec, result)
        if chart:
            out["charts"] = [chart]

    return out


_PERIOD_NAME_HINTS = ("period", "month", "date", "week", "quarter", "year")


def _infer_period_column(rows: list) -> str:

    if not rows:
        return ""
    keys = list(rows[0].keys())
    for key in keys:
        if any(hint in key.lower() for hint in _PERIOD_NAME_HINTS):
            return key
    for key in keys:
        if forecast_tools._parse_date(rows[0].get(key)) is not None:
            return key
    return ""


def _infer_value_column(rows: list, period_col: str) -> str:

    if not rows:
        return ""
    for key, value in rows[0].items():
        if key == period_col:
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return key
    return ""


def _reorder_for_item(state: dict, rows: list, spec: dict) -> dict:

    entities = state.get("entities") or {}
    item_code = (entities.get("item_code") or "").strip()
    if not item_code:
        
        return {}


    period_col = spec.get("period_column") or _infer_period_column(rows)
    value_col = spec.get("value_column") or _infer_value_column(rows, period_col)

    _, values = forecast_tools.extract_series(rows, period_col or "", value_col or "")
    if not values:
        return {}

    user = permissions.from_state(state)
    inputs = reorder_inputs_for(user, item_code, (entities.get("branch") or "").strip())
    projection = forecast_tools.reorder_projection(
        values=values,
        available_qty=inputs.get("available_qty"),
        lead_time_days=inputs.get("lead_time_days"),
        safety_days=inputs.get("safety_days"),
    )
    projection["item_code"] = item_code
    projection["uom"] = inputs.get("uom")
    projection["stock_by_branch"] = inputs.get("branches") or []


    timing = forecast_tools.purchase_timing_projection(
        monthly_consumption=values,
        purchase_events=purchase_history_for(user, item_code),
        total_issued=sum(values),
    )
    if timing:
        projection["purchase_timing"] = timing
    return projection


def _build_forecast_chart(rows: list, spec: dict, result: dict) -> dict:


    periods, values = forecast_tools.extract_series(
        rows, spec.get("period_column", ""), spec.get("value_column", "")
    )
    if not periods:
        return {}

    projections = result.get("projections") or []
    proj_periods = result.get("projected_periods") or [
        f"+{i + 1}" for i in range(len(projections))
    ]

    data = [{"period": p, "actual": round(v, 2), "forecast": None} for p, v in zip(periods, values)]
    if data:
        
        data[-1]["forecast"] = data[-1]["actual"]
    data += [{"period": fp, "actual": None, "forecast": fv} for fp, fv in zip(proj_periods, projections)]

    measure = spec.get("value_column", "value")
    method = result.get("method", "forecast")
    return {
        "type": "line",
        "x": "period",
        "y": ["actual", "forecast"],
        "title": f"{measure} — history & {method} forecast",
        "data": data,
    }
