import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

from backend.context.clock import Window
from backend.context.entities import (
    CONSIGNMENT_TYPE_VALUES, MODE_OF_SHIPMENT_GROUPS, MODE_OF_SHIPMENT_VALUES,
    MOVEMENT_TYPE_VALUES, ORDER_TYPE_VALUES, REQUISITION_TYPE_VALUES, items_of,
)
from backend.metrics import _purchases, registry
from backend.metrics.base import (
    DEPARTMENTS as _DEPARTMENTS, ISSUANCE_STATUSES, NARROWING_FIELDS, Metric,
)


ORDER_TYPES = ORDER_TYPE_VALUES
DEPARTMENTS = _DEPARTMENTS
MOVEMENT_TYPES = MOVEMENT_TYPE_VALUES
REQUISITION_TYPES = REQUISITION_TYPE_VALUES
CONSIGNMENT_TYPES = CONSIGNMENT_TYPE_VALUES
MODES_OF_SHIPMENT = MODE_OF_SHIPMENT_VALUES


_REGEX_SPECIAL = set(".^$*+?()[]{}|\\")


TOP_N_MAX = 1000


class MetricDeclined(Exception):
    pass


@dataclass(frozen=True)
class Rendered:
    sql: str
    params: Dict[str, Any]
    scope: Dict[str, Any]
    clarify: Optional[Dict[str, Any]] = field(default=None)


def _fold(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().casefold()


def _match(value: str, allowed: Iterable[str]) -> Optional[str]:

    wanted = _fold(value)
    return next((a for a in allowed if _fold(a) == wanted), None)


def _contains(text: str) -> str:

    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _singular(word: str) -> str:

    if len(word) > 3 and word.lower().endswith("s") and not word.lower().endswith("ss"):
        return word[:-1]
    return word


def _name_pattern(names: Iterable[str]) -> str:


    words = sorted({_singular(re.sub(r"\s+", " ", n).strip()).casefold() for n in names})
    escaped = ["".join("\\" + ch if ch in _REGEX_SPECIAL else ch for ch in w) for w in words]
    return "[[:<:]](" + "|".join(escaped) + ")s?[[:>:]]"


def _question(what: str, value: str, allowed: Iterable[str], unit: str) -> Dict[str, Any]:
    options = list(allowed)
    return {
        "question": (f"Which {what} do you mean? \"{value}\" is not a {what} of "
                     f"{unit}. It can be one of: {', '.join(options)}."),
        "options": options,
    }


def _ignored(metric: Metric, parameter: str, value: Any) -> Dict[str, Any]:
    return {"parameter": parameter, "value": value,
            "reason": f"{metric.unit} cannot be filtered by {parameter}"}


NARROWING = NARROWING_FIELDS


_PERIOD_FIELDS = ("period", "period_start", "period_end")


def _set(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    return value not in (None, [], ())


def _implied_fold(text: Any) -> str:
    return re.sub(r"[\s_\-]+", " ", str(text)).strip().casefold()


def implied(metric: Metric, key: str, value: Any) -> bool:


    values = metric.implies.get(key) or ()
    return isinstance(value, str) and _implied_fold(value) in {_implied_fold(v) for v in values}


def _issuance_status_named(status: str, question: str) -> bool:


    words = re.sub(r"[\s_-]+", " ", (question or "").lower())
    name = re.sub(r"(?<=[a-z])(?=issuence)", " ", status.lower())   
    pattern = r"(?<![a-z])" + r"\s?".join(map(re.escape, name.split())) + r"(?![a-z])"
    return re.search(pattern, words) is not None


def drop_unnamed_issuance_status(entities: Optional[Dict[str, Any]],
                                 question: str) -> Dict[str, Any]:


    entities = dict(entities or {})
    status = entities.get("status")
    if isinstance(status, str):
        known = {_implied_fold(s): s for s in ISSUANCE_STATUSES}
        canonical = known.get(_implied_fold(status))
        if canonical and not _issuance_status_named(canonical, question):
            entities["status"] = None
    return entities


def unapplied_filters(name: str, entities: Optional[Dict[str, Any]],
                      item_codes: Optional[Iterable[str]] = None,
                      period: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:


    metric = registry.get(name)
    entities = entities or {}
    takes = metric.filters
    out = []
    names = items_of(entities)
    codes = [c for c in (item_codes or []) if str(c).strip()]
    if not metric.item_subject:
        takes_names = "items" in takes or "item_name" in takes
        if (names and not takes_names) or (codes and not names and "items" not in takes):
            out.append({"parameter": "items", "value": names or sorted(codes)})
    for key in NARROWING:
        if key in ("items", "period"):
            continue
        if (_set(entities.get(key)) and key not in takes
                and not implied(metric, key, entities[key])):
            out.append({"parameter": key, "value": entities[key]})
    window = Window.from_dict(period)
    if window is not None and window.is_bounded and "period" not in takes:
        out.append({"parameter": "period", "value": window.label()})
    return out


def declined_reason(name: str, unapplied: List[Dict[str, Any]]) -> str:

    listed = "; ".join(f"{u['parameter']} ({u['value']})" for u in unapplied)
    return (f"{name} cannot apply the question's filter(s): {listed}. Answering with it "
            "would be broader than the question")


def kept_entities(name: str, entities: Optional[Dict[str, Any]]) -> Dict[str, Any]:


    metric = registry.get(name)
    takes = metric.filters
    keep = {key for key in takes if key not in ("items", "item_name", "period")}
    if "items" in takes or "item_name" in takes:
        keep.add("items")
    if "period" in takes:
        keep.update(_PERIOD_FIELDS)
    
    
    keep.add("top_n")
    if metric.bases:
        keep.add("basis")
    return {k: v for k, v in (entities or {}).items() if k in keep and _set(v)}


def render(name: str, entities: Optional[Dict[str, Any]] = None,
           item_codes: Optional[Iterable[str]] = None,
           period: Optional[Dict[str, Any]] = None,
           breakdown_by: Optional[str] = None) -> Rendered:
    metric = registry.get(name)
    entities = entities or {}
    unapplied = unapplied_filters(name, entities, item_codes, period)
    if unapplied:
        raise MetricDeclined(declined_reason(name, unapplied))
    params: Dict[str, Any] = {}
    applied: Dict[str, Any] = {}
    ignored: List[Dict[str, Any]] = []
    takes = metric.filters

    def clarified(question):
        return Rendered("", {}, _scope(metric, applied, None, ignored), question)

    
    names = items_of(entities)
    codes = sorted({str(c).strip() for c in (item_codes or []) if str(c).strip()})
    if not metric.item_subject and (names or codes):
        if "item_name" in takes and names:
            
            params["name_pattern"] = _name_pattern(names)
            applied["items"] = names
        elif "items" in takes:
            if not codes:
                raise MetricDeclined(
                    f"the named item(s) {', '.join(names)} did not resolve to item codes")
            params["item_codes"] = codes
            applied["items"] = names
            applied["item_codes"] = codes

    
    branch = entities.get("branch")
    if branch:
        if branch in metric.excluded_branches:
            return clarified(_purchases.out_of_scope_question(branch))
        if "branch" in takes:
            params["branch"] = applied["branch"] = branch


    free_text = ["supplier", "customer", "category"]
    if not metric.departments:
        free_text.append("department")
    for key in free_text:
        text = (entities.get(key) or "").strip()
        if not text:
            continue
        if key in takes:
            params[key] = _contains(text)
            applied[key] = text

    
    fixed = ((("department", metric.departments, "department"),) if metric.departments else ()) + (
        ("status", metric.statuses, "status"),
        ("order_type", ORDER_TYPES, "order type"),
        ("movement_type", MOVEMENT_TYPES, "movement type"),
        ("requisition_type", REQUISITION_TYPES, "requisition type"),
        ("consignment_type", CONSIGNMENT_TYPES, "consignment type"),
        ("mode_of_shipment", MODES_OF_SHIPMENT, "mode of shipment"),
    )
    for key, allowed, what in fixed:
        value = (entities.get(key) or "").strip()
        if not value:
            continue
        if key not in takes:
            continue
        canonical = _match(value, allowed)
        if canonical is None:
            return clarified(_question(what, value, allowed, metric.unit))
        applied[key] = canonical
        if key == "mode_of_shipment":
            
            
            params[key] = list(MODE_OF_SHIPMENT_GROUPS.get(canonical, (canonical,)))
        else:
            params[key] = canonical

    
    top_n = entities.get("top_n")
    if top_n is not None:
        if metric.ranks and isinstance(top_n, int) and 1 <= top_n <= TOP_N_MAX:
            params["top_n"] = applied["top_n"] = top_n
        else:
            ignored.append(_ignored(metric, "top_n", top_n))
    elif metric.ranks and metric.default_top_n:
        
        
        params["top_n"] = applied["top_n"] = metric.default_top_n

    
    basis = entities.get("basis")
    if basis:
        if metric.bases:
            if basis not in metric.bases:
                raise MetricDeclined(f"{metric.name} ranks by {', '.join(metric.bases)}, "
                                     f"not by {basis}")
            applied["basis"] = basis
    elif len(metric.bases) > 1:
        
        applied["basis"] = metric.bases[0]


    window = Window.from_dict(period)
    period_scope = None
    if window is not None and window.is_bounded:
        if "period" in takes:
            start = window.start.replace(day=1) if metric.month_floor else window.start
            params["period_start"] = start
            params["period_end"] = window.end + timedelta(days=1)
            period_scope = {"token": window.token, "start": window.start.isoformat(),
                            "end": window.end.isoformat(), "label": window.label(),
                            "column": metric.period_label}

    present = {key for key in takes if _bound(key, params)}
    conditions = "".join(f"\n  AND {takes[key]}" for key in takes if key in present)
    if metric.ranks and "top_n" in params:
        present.add("top_n")
    if len(metric.bases) > 1:
        present.add(f"basis={applied['basis']}")
    sql = metric.template(frozenset(present)).format(
        filters=conditions, limit="LIMIT :top_n" if "top_n" in params else "",
    ).strip()
    scope = _scope(metric, applied, period_scope, ignored)
    if breakdown_by and breakdown_by in metric.dimensions:
        column = metric.dimensions[breakdown_by]
        sql = grouped_sql(sql, column, metric.breakdown_sums)
        scope = {**scope, "grain": f"one row per {_DIMENSION_NOUN.get(breakdown_by, breakdown_by)}",
                 "breakdown": {"by": breakdown_by, "column": column,
                               "sums": list(metric.breakdown_sums)},
                 
                 "columns": {"rows": {"kind": "count", "unit": "", "unit_column": ""},
                             **{c: metric.columns[c].as_dict()
                                for c in metric.breakdown_sums if c in metric.columns}},
                 "notes": scope["notes"] + [
                     f"Breakdown by {breakdown_by}: each row is one {column} with how many "
                     f"{metric.unit} it holds (rows), counted in SQL over the same "
                     "population and filters as the figure it breaks down."]}
    return Rendered(sql, params, scope)


_DIMENSION_NOUN = {"movement_type": "movement type", "requisition_type": "requisition type",
                   "order_type": "order type"}


def grouped_sql(sql: str, column: str, sums: Iterable[str] = ()) -> str:


    select = [f"t.{column}", "COUNT(*) AS rows"] + [f"SUM(t.{c}) AS {c}" for c in sums]
    return (f"SELECT {', '.join(select)}\nFROM (\n{sql}\n) AS t\n"
            f"GROUP BY t.{column}\nORDER BY t.{column}")


def _bound(key: str, params: Dict[str, Any]) -> bool:
    if key == "items":
        return "item_codes" in params
    if key == "item_name":
        return "name_pattern" in params
    if key == "period":
        return "period_start" in params
    return key in params


def _scope(metric: Metric, applied, period_scope, ignored) -> Dict[str, Any]:
    return {
        "metric": metric.name,
        "definition": metric.definition,
        "grain": metric.grain,
        "unit": metric.unit,
        "kind": metric.kind,
        "ranks": metric.ranks,
        "source": metric.source,
        "definition_ref": metric.definition_ref,
        
        "columns": {name: column.as_dict() for name, column in metric.columns.items()},
        "permissions": list(metric.permissions),
        "parameters": dict(applied),
        "period": period_scope,
        "ignored": list(ignored),
        "notes": list(dict.fromkeys(
            list(metric.notes) + [note for key, note in metric.filter_notes.items()
                                  if key in applied]
            + [note for key, note in metric.absent_notes.items() if key not in applied])),
        "row_count": None,
        "totals": {},
    }


def with_result(scope: Dict[str, Any], rows: List[Dict[str, Any]]) -> Dict[str, Any]:


    out = {**scope, "row_count": len(rows)}
    metric = registry.get(scope["metric"])
    breakdown = scope.get("breakdown") or {}
    
    
    columns = ["rows", *breakdown.get("sums", [])] if breakdown else metric.totals
    totals = {}
    for column in columns:
        values = [r.get(column) for r in rows if isinstance(r.get(column), (int, float, Decimal))
                  and not isinstance(r.get(column), bool)]
        total = sum(values) if values else None
        totals[column] = {"sum": total, "rows_with_value": len(values)}
    out["totals"] = totals
    return out


def _literal(value: Any) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if isinstance(value, date):
        return f"DATE '{value.isoformat()}'"
    if isinstance(value, (list, tuple)):
        return "ARRAY[" + ", ".join(_literal(v) for v in value) + "]"
    return "'" + str(value).replace("'", "''") + "'"


def display_sql(sql: str, params: Dict[str, Any]) -> str:


    if not params:
        return sql
    return re.sub(r"(?<!:):([a-z_][a-z0-9_]*)",
                  lambda m: _literal(params[m.group(1)]) if m.group(1) in params else m.group(0),
                  sql)
