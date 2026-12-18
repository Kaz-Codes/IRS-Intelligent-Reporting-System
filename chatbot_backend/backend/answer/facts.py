import datetime
import re
from collections import Counter
from decimal import Decimal
from typing import Any, Dict, List, Optional


UNIT_COLUMNS = ("uom", "unit", "units", "unit_of_measurement", "unit_of_measure",
                "default_unit_of_measurement", "line_uom")
CURRENCY_COLUMNS = ("currency",)


_QUANTITY = re.compile(r"qty|quantity", re.I)

_MONEY = re.compile(r"amount|value|price|cost|spend|freight|pkr|total_foreign|foreign", re.I)
_PKR = re.compile(r"pkr", re.I)


_NOT_SUMMED = re.compile(
    r"(^|_)(id|ids|code|no|number|year|month|day|rank|lat|lon|age)$|^id_|_id_"
    r"|price|rate|pct|percent|ratio|share|avg|average|mean|median|days|cover|lead_time"
    r"|delay|score|factor",
    re.I)

TOP_VALUES = 8

SPREAD_LIMIT = 12


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    return None


def _date(value: Any) -> Optional[str]:
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()[:10]
    return None


def _clean(total: float):

    rounded = round(total, 6)
    return int(rounded) if rounded == int(rounded) else rounded


def unit_key(value: Any) -> Optional[str]:

    if value is None:
        return None
    text = str(value).strip()
    return text or None


def unit_column(columns) -> Optional[str]:
    for name in columns:
        if name.lower() in UNIT_COLUMNS or name.lower().endswith("_uom"):
            return name
    return None


def currency_column(columns) -> Optional[str]:
    for name in columns:
        if name.lower() in CURRENCY_COLUMNS:
            return name
    return None


def is_quantity(column: str) -> bool:
    return bool(_QUANTITY.search(column)) and not _MONEY.search(column)


def is_summable(column: str) -> bool:
    return not _NOT_SUMMED.search(column)


def declared_kind(column: str, declared: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:


    entry = (declared or {}).get(column)
    return entry if isinstance(entry, dict) and entry.get("kind") else None


def reading(column: str, row_columns, declared: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:


    names = list(row_columns or [])
    d = declared_kind(column, declared)
    if d is not None:
        unit_col = d.get("unit_column") or ""
        return {"kind": d["kind"], "unit": d.get("unit") or None,
                "unit_column": unit_col if unit_col in names else None}
    if is_quantity(column):
        return {"kind": "quantity", "unit": None, "unit_column": unit_column(names)}
    if _MONEY.search(column):
        return {"kind": "money", "unit": "PKR" if _PKR.search(column) else None,
                "unit_column": None if _PKR.search(column) else currency_column(names)}
    return {"kind": "plain", "unit": None, "unit_column": None}


def grouping_column(column: str, columns) -> Optional[str]:


    if is_quantity(column):
        return unit_column(columns)
    if _MONEY.search(column) and not _PKR.search(column):
        return currency_column(columns)
    return None


def _declared_plan(declared: Dict[str, Any], columns):

    kind, unit, unit_col = declared["kind"], declared.get("unit") or "", declared.get("unit_column") or ""
    if kind in ("measure", "price"):
        return False, None, unit or None
    if kind == "count":
        return True, None, None
    if unit_col and unit_col in columns:
        return True, unit_col, None
    if unit:
        return True, None, unit
    
    
    return kind == "money", None, None


def _number_column(name: str, values: List[float], rows: List[dict], columns,
                   declared: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"kind": "number", "min": _clean(min(values)), "max": _clean(max(values)),
                           "sum": None, "sum_by": None, "unit": None}
    spread = Counter(values)
    if len(spread) <= SPREAD_LIMIT:
        out["spread"] = [[_clean(v), n] for v, n in sorted(spread.items())]
    if declared is not None:
        out["declared"] = declared["kind"]
        summable, group, fixed = _declared_plan(declared, columns)
        if fixed:
            out["unit"] = fixed
        if not summable:
            return out
    else:
        if not is_summable(name):
            return out
        group = grouping_column(name, columns)
    if group is None:
        out["sum"] = _clean(sum(values))
        return out
    sums: Dict[str, float] = {}
    labels: Dict[str, str] = {}
    for row in rows:
        v = _number(row.get(name))
        if v is None:
            continue
        label = unit_key(row.get(group)) or "(none)"
        key = label.lower()
        labels.setdefault(key, label)
        sums[key] = sums.get(key, 0.0) + v
    out["sum_by"] = {"column": group, "sums": {labels[k]: _clean(s) for k, s in sums.items()}}
    if len(sums) == 1:
        (key,) = sums
        out["sum"] = _clean(sums[key])
        if key != "(none)":
            out["unit"] = labels[key]
    return out


def compute(rows: List[dict], *, complete: bool = True,
            columns: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:


    rows = list(rows or [])
    facts: Dict[str, Any] = {"rows": len(rows), "complete": bool(complete), "columns": {}}
    if not rows:
        return facts
    declared = columns
    columns = list(rows[0].keys())
    for name in columns:
        values = [r.get(name) for r in rows]
        present = [v for v in values if v is not None]
        entry: Dict[str, Any] = {"count": len(present), "nulls": len(values) - len(present)}
        if not present:
            entry["kind"] = "empty"
            facts["columns"][name] = entry
            continue
        numbers = [_number(v) for v in present]
        if all(n is not None for n in numbers):
            entry.update(_number_column(name, numbers, rows, columns,
                                        declared_kind(name, declared)))
            entry["distinct"] = len(set(numbers))
        elif all(_date(v) for v in present):
            dates = sorted(_date(v) for v in present)
            entry.update({"kind": "date", "min": dates[0], "max": dates[-1],
                          "distinct": len(set(dates))})
        else:
            counts = Counter(str(v) for v in present)
            entry.update({"kind": "text", "distinct": len(counts),
                          "top": [[v, n] for v, n in counts.most_common(TOP_VALUES)]})
        facts["columns"][name] = entry
    return facts


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def text(facts: Dict[str, Any]) -> str:


    if not facts or not facts.get("rows"):
        return ""
    head = (f"over all {facts['rows']:,} row(s) of the result" if facts.get("complete")
            else f"over the {facts['rows']:,} fetched row(s) only - not the whole result, so "
                 "no total, count or extreme here describes every matching row")
    lines = [f"COLUMN FACTS, computed by the system {head}:"]
    for name, entry in facts["columns"].items():
        if entry.get("kind") == "empty":
            lines.append(f"  {name}: all values are NULL")
            continue
        bits = [f"count={entry['count']:,}"]
        if entry.get("nulls"):
            bits.append(f"nulls={entry['nulls']:,}")
        bits.append(f"distinct={entry.get('distinct', 0):,}")
        if entry.get("kind") in ("number", "date"):
            bits.append(f"min={_fmt(entry['min'])}")
            bits.append(f"max={_fmt(entry['max'])}")
        if entry.get("sum") is not None:
            bits.append(f"sum={_fmt(entry['sum'])}" + (f" {entry['unit']}" if entry.get("unit") else ""))
        by = entry.get("sum_by")
        if by and (entry.get("sum") is None or len(by["sums"]) > 1):
            per = ", ".join(f"sum[{u}]={_fmt(s)}" for u, s in by["sums"].items())
            bits.append(f"{per} (by {by['column']}; never add these together)")
        line = f"  {name}: " + " ".join(bits)
        if entry.get("spread"):
            line += "; spread " + ", ".join(f"{_fmt(v)}->{n:,} rows" for v, n in entry["spread"])
        if entry.get("top"):
            line += "; most common " + ", ".join(f"{v!r}={n:,}" for v, n in entry["top"])
        lines.append(line)
    return "\n".join(lines)
