from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, List, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from backend.config import EFFORT_ACCURATE, structured_llm
from backend.context import profile
from backend.observability import log_compute_skipped
from backend.prompts.compute_prompt import COMPUTE_SYSTEM_PROMPT, build_compute_prompt
from backend.tools import stats
from backend.tools.stats import StatResult, is_null, is_number

ROW_OPTIONS = frozenset({"order_by", "label_column"})


@dataclass(frozen=True)
class _Spec:
    n_columns: int
    label: str
    run: Callable[[List[list], "ComputeOptions"], StatResult]
    required: FrozenSet[str] = frozenset()
    optional: FrozenSet[str] = frozenset()


FUNCTIONS: Dict[str, _Spec] = {
    "correlation": _Spec(
        2, "Pearson correlation", lambda c, o: stats.correlation(c[0], c[1])),
    "coefficient_of_variation": _Spec(
        1, "Coefficient of variation (%)", lambda c, o: stats.coefficient_of_variation(c[0])),
    "percentiles": _Spec(
        1, "Percentiles", lambda c, o: stats.percentiles(c[0], o.percentiles),
        required=frozenset({"percentiles"})),
    "z_scores": _Spec(
        1, "Z-scores", lambda c, o: stats.z_scores(c[0]), optional=ROW_OPTIONS),
    "hhi": _Spec(
        1, "Concentration (HHI, 0-10,000)", lambda c, o: stats.hhi(c[0])),
    "gini": _Spec(
        1, "Gini coefficient (0-1)", lambda c, o: stats.gini(c[0])),
    "growth_period_over_period": _Spec(
        1, "Growth period over period (%)",
        lambda c, o: stats.growth_period_over_period(c[0]), optional=ROW_OPTIONS),
    "growth_compound": _Spec(
        1, "Compound growth per period (%)",
        lambda c, o: stats.growth_compound(c[0], o.periods),
        optional=frozenset({"order_by", "periods"})),
    "moving_average": _Spec(
        1, "Moving average", lambda c, o: stats.moving_average(c[0], o.window),
        required=frozenset({"window"}), optional=ROW_OPTIONS),
}

FunctionName = Literal[tuple(FUNCTIONS)]


class ComputeOptions(BaseModel):
    percentiles: Optional[List[float]] = Field(
        description="percentiles only: numbers from 0 to 100.")
    window: Optional[int] = Field(
        description="moving_average only: values per window, >= 1.")
    periods: Optional[int] = Field(
        description="growth_compound only: number of periods, >= 1.")
    order_by: Optional[str] = Field(
        description="Result column that puts rows in time order.")
    label_column: Optional[str] = Field(
        description="Result column that names each row in a per-row result.")


class ComputeChoice(BaseModel):
    function: Optional[FunctionName] = Field(
        description="The library function to run, or null when none answers the task.")
    columns: List[str] = Field(description="Value column(s) from the result.")
    group_by: List[str] = Field(description="Columns to group by, or empty.")
    options: ComputeOptions = Field(
        description="Options for the chosen function; every one null when it needs none.")


NO_OPTIONS = ComputeOptions(percentiles=None, window=None, periods=None,
                            order_by=None, label_column=None)


class _Invalid(ValueError):
    pass


def _set_options(options: ComputeOptions) -> Dict[str, object]:
    return {k: v for k, v in options.model_dump().items() if v is not None}


def _validate(choice: ComputeChoice, columns: List[str], rows: List[dict]) -> _Spec:

    if choice.function is None:
        raise _Invalid("the model chose no library function for this task")
    spec = FUNCTIONS.get(choice.function)
    if spec is None:
        raise _Invalid(f"unknown function {choice.function!r}")
    if len(choice.columns) != spec.n_columns:
        raise _Invalid(f"{choice.function} takes {spec.n_columns} column(s), "
                       f"got {len(choice.columns)}")

    for name in [*choice.columns, *choice.group_by]:
        if name not in columns:
            raise _Invalid(f"column {name!r} is not in the result")
    for name in choice.columns:
        present = [r.get(name) for r in rows if not is_null(r.get(name))]
        if not present or not all(is_number(v) for v in present):
            raise _Invalid(f"column {name!r} is not numeric")

    options = choice.options or NO_OPTIONS
    given = set(_set_options(options))
    extra = given - spec.required - spec.optional
    if extra:
        raise _Invalid(f"option(s) {sorted(extra)} do not apply to {choice.function}")
    missing = spec.required - given
    if missing:
        raise _Invalid(f"{choice.function} needs option(s) {sorted(missing)}")

    if options.percentiles is not None:
        ps = options.percentiles
        if not ps or not all(is_number(p) and 0 <= p <= 100 for p in ps):
            raise _Invalid("percentiles must be a non-empty list of numbers 0-100")
    for name in ("window", "periods"):
        value = getattr(options, name)
        if value is not None and (not is_number(value) or int(value) != value or value < 1):
            raise _Invalid(f"{name} must be a whole number of at least 1")
    for name in ("order_by", "label_column"):
        value = getattr(options, name)
        if value is not None and value not in columns:
            raise _Invalid(f"{name} column {value!r} is not in the result")
    return spec


def _groups(rows: List[dict], group_by: List[str]) -> Dict[str, List[dict]]:

    out: Dict[str, List[dict]] = {}
    for row in rows:
        key = " / ".join(str(row.get(g)) for g in group_by)
        out.setdefault(key, []).append(row)
    return out


def _ordered(rows: List[dict], order_by: Optional[str]) -> List[dict]:
    if not order_by:
        return rows
    try:
        return sorted(rows, key=lambda r: (1, 0) if is_null(r.get(order_by)) else (0, r.get(order_by)))
    except TypeError as exc:
        raise _Invalid(f"order_by column {order_by!r} cannot be sorted") from exc


def _number(value):
    return None if value is None else round(float(value), 6)


def _facts(function: str, columns: List[str], group: str, rows: List[dict],
           options: ComputeOptions, result: StatResult) -> List[dict]:
    base = {"function": function, "columns": ", ".join(columns), "group": group}
    left_out = (f"{result.ignored} empty or infinite value(s) left out"
                if result.ignored else "")
    value = result.value
    if value is None:
        note = "; ".join(n for n in (result.reason, left_out) if n)
        return [{**base, "label": "", "value": None, "note": note}]
    if isinstance(value, dict):
        note = "; ".join(n for n in (result.reason, left_out) if n)
        return [{**base, "label": f"p{p:g}", "value": _number(v),
                 "note": note if v is None else left_out}
                for p, v in value.items()]
    if isinstance(value, list):
        label_column = options.label_column or options.order_by
        empty = "no value for this row" + (f" ({result.reason})" if result.reason else "")
        facts = []
        for i, (row, v) in enumerate(zip(rows, value), start=1):
            label = row.get(label_column) if label_column else None
            facts.append({
                **base,
                "label": f"row {i}" if label is None else str(label),
                "value": _number(v),
                "note": "" if v is not None else empty,
            })
        return facts
    return [{**base, "label": "", "value": _number(value), "note": left_out}]


def _skip(reason: str) -> dict:
    log_compute_skipped(reason)
    return {"computation_code": "", "computation_result": None, "computation_error": ""}


def compute_agent(state: dict) -> dict:
    question = state.get("rewritten_query") or state.get("user_query", "")
    task = state.get("computation_task") or question
    rows = state.get("retrieved_data") or []
    columns = state.get("columns") or (list(rows[0].keys()) if rows else [])
    if not rows:
        return _skip("no rows to compute over")

    try:
        choice = structured_llm(ComputeChoice, effort=EFFORT_ACCURATE).invoke([
            SystemMessage(content=profile.system_prompt(COMPUTE_SYSTEM_PROMPT, state)),
            HumanMessage(content=build_compute_prompt(task, question, columns, rows)),
        ])
    except Exception as exc:
        return _skip(f"no valid choice from the model: {type(exc).__name__}")

    try:
        spec = _validate(choice, columns, rows)
        options = choice.options or NO_OPTIONS
        facts = []
        for group, group_rows in _groups(rows, choice.group_by).items():
            group_rows = _ordered(group_rows, options.order_by)
            values = [[r.get(c) for r in group_rows] for c in choice.columns]
            result = spec.run(values, options)
            facts.extend(_facts(choice.function, choice.columns, group, group_rows,
                                options, result))
    except _Invalid as exc:
        return _skip(str(exc))

    call = (f"{choice.function}(columns={choice.columns!r}, group_by={choice.group_by!r}, "
            f"options={_set_options(options)!r})")
    explanation = f"{spec.label} of {', '.join(choice.columns)}"
    if choice.group_by:
        explanation += f" by {', '.join(choice.group_by)}"
    return {
        
        "computation_code": call,
        "computation_explanation": explanation,
        "computation_result": {
            "kind": "table",
            "columns": ["function", "columns", "group", "label", "value", "note"],
            "rows": facts,
        },
        "computation_attempts": 1,
        "computation_error": "",
    }
