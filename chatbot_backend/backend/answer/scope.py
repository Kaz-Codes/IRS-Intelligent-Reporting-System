from typing import Any, Dict, List, Optional

from backend.metrics.base import AD_HOC


WRITER_ROWS = 50
WRITER_CELLS = 400


def writer_rows(rows: List[dict]) -> int:

    if not rows:
        return 0
    columns = max(1, len(rows[0]))
    return max(1, min(WRITER_ROWS, len(rows), WRITER_CELLS // columns))


_SOURCE_BY_PERMISSION = {
    "can_view_imports_consignments": "Imports",
    "can_view_logistics_consignments": "Exports",
    "can_view_trucking_consignments": "Trucking",
    "can_view_inventory_dashboard": "Stores",
    "can_view_master": "Stores",
    "can_view_purchases_dashboard": "Procurement",
}


_SOURCE_BY_TABLE_PREFIX = (
    ("consignment", "Imports"), ("payments", "Imports"), ("eta_revision", "Imports"),
    ("status_update", "Imports"), ("v_import", "Imports"),
    ("logistics_", "Exports"), ("trucking_", "Trucking"), ("transporter", "Trucking"),
    ("purchases_data", "Procurement"), ("suppliers", "Procurement"),
    ("stock", "Stores"), ("issuance", "Stores"), ("store_requisition", "Stores"),
    ("items", "Stores"), ("v_item", "Stores"), ("v_out_of_stock", "Stores"),
    ("v_dead_stock", "Stores"), ("v_branch", "Stores"),
)


def _source(scope: Dict[str, Any], tables: List[str]) -> Optional[str]:
    by_permission = _SOURCE_BY_PERMISSION.get(scope.get("permission") or "")
    if by_permission:
        return by_permission
    found = []
    for table in tables or []:
        name = str(table).lower().split(".")[-1]
        for prefix, module in _SOURCE_BY_TABLE_PREFIX:
            if name.startswith(prefix) and module not in found:
                found.append(module)
                break
    return ", ".join(found) or None


def _filters(scope: Dict[str, Any]) -> List[str]:
    out = []
    for key, value in (scope.get("parameters") or {}).items():
        if key in ("item_codes", "period_start", "period_end", "name_pattern") or value in (None, "", []):
            continue
        shown = ", ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value)
        out.append(f"{key} = {shown}")
    codes = (scope.get("parameters") or {}).get("item_codes")
    if codes:
        out.append(f"item codes = {', '.join(map(str, codes))}")
    for item in scope.get("ignored") or []:
        out.append(f"not applied: {item.get('parameter')} ({item.get('value')})")
    if scope.get("fallback_from"):
        out.append(f"written query (no catalogue metric covered: {scope['fallback_from']})")
    return out


def _period(scope: Dict[str, Any], window: Optional[dict]) -> Optional[Dict[str, Any]]:
    period = scope.get("period") or window
    if not period or not period.get("start") or not period.get("end"):
        return None
    return {"start": str(period["start"])[:10], "end": str(period["end"])[:10],
            "label": period.get("label") or f"{period['start']} to {period['end']}"}


def build(part: Dict[str, Any], window: Optional[dict] = None) -> Dict[str, Any]:


    scope = part.get("scope") or {}
    metric = scope.get("metric") or AD_HOC
    ad_hoc = metric == AD_HOC
    fetched = part.get("row_count", len(part.get("retrieved_data") or []))
    rows = list(part.get("retrieved_data") or [])
    row_count = fetched if ad_hoc or scope.get("row_count") is None else scope.get("row_count")
    return {
        "metric": metric,
        "population": (scope.get("definition") if not ad_hoc else None)
        or part.get("description") or "the rows the query returned",
        "filters": _filters(scope),
        "grain": scope.get("grain") or "one row per result row",
        "unit": scope.get("unit") if not ad_hoc else None,
        "source": _source(scope, part.get("tables_used") or []),
        "period": _period(scope, window),
        "row_count": row_count,
        "rows_omitted": int(scope.get("rows_omitted") or 0),
        "more_rows": bool(scope.get("more_rows")),
        "row_limit": scope.get("row_limit"),
        "rows_listed": writer_rows(rows),
        "rows_passed": len(rows),
        "totals": {k: v for k, v in (scope.get("totals") or {}).items()
                   if isinstance(v, dict) and v.get("sum") is not None},
        "breakdown": scope.get("breakdown"),
        
        
        "columns": dict(scope.get("columns") or {}),
        "definition_ref": scope.get("definition_ref"),
        "ignored": list(scope.get("ignored") or []),
        "notes": list(scope.get("notes") or []),
    }


def text(answer_scope: Dict[str, Any]) -> str:

    s = answer_scope
    lines = [f"Scope (set by the system): {s['population']}.", f"- Each row is {s['grain']}."]
    if s.get("source"):
        lines.append(f"- Source: {s['source']}.")
    if s.get("more_rows"):
        lines.append(f"- More than {s['row_limit']:,} rows matched (fact `row_limit`); only "
                     f"{s['row_count']:,} were fetched. The total is NOT known: never state a "
                     "total, a count of all rows or a sum over them.")
    elif s.get("row_count") is not None:
        unit = s.get("unit") or "rows"
        lines.append(f"- Count: {s['row_count']:,} {unit} (fact `row_count`), counted by the "
                     "system over the whole result. A 'how many' question is answered with it.")
    if s.get("rows_omitted"):
        lines.append(f"- {s['rows_omitted']:,} of the {s['row_count']:,} rows are not passed on "
                     "(fact `rows_omitted`); the count, totals and column facts cover all of them.")
    left_out = int(s.get("rows_passed") or 0) - int(s.get("rows_listed") or 0)
    if left_out > 0:
        lines.append(f"- Only the first {s['rows_listed']:,} rows are listed for you; "
                     f"{left_out:,} fetched row(s) are not listed (the prompt's row and cell "
                     "budget). The count, totals and column facts cover them all.")
    if s.get("filters"):
        lines.append("- Filtered on: " + "; ".join(s["filters"]) + ".")
    if s.get("period"):
        lines.append(f"- Period: {s['period']['label']}, inclusive.")
    for name, total in (s.get("totals") or {}).items():
        lines.append(f"- Total {name}: {total['sum']:,} (fact `total.{name}`), over "
                     f"{total.get('rows_with_value', 0):,} row(s) carrying a value.")
    for item in s.get("ignored") or []:
        lines.append(f"- Not applied: {item.get('parameter')} ({item.get('value')}) - "
                     f"{item.get('reason', '')}. Say so in the answer.")
    lines.extend(f"- {note}" for note in s.get("notes") or [])
    return "\n".join(lines)
