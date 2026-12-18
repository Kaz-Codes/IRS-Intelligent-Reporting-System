import datetime
import re
import decimal
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.config import SQL_TIMEOUT_MS, get_engine


class QueryExecutionError(RuntimeError):
    pass


def _to_jsonable(value: Any) -> Any:

    if isinstance(value, decimal.Decimal):
        
        
        return float(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, datetime.timedelta):
        return value.days
    if isinstance(value, memoryview):
        return value.tobytes().decode("utf-8", errors="replace")
    return value


def run_query(sql: str, params: Optional[Dict[str, Any]] = None,
              max_rows: Optional[int] = None) -> Tuple[List[str], List[Dict[str, Any]]]:


    try:
        with get_engine().connect() as conn:
            
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {SQL_TIMEOUT_MS}"))

            result = conn.execute(text(sql), params or {})
            columns = list(result.keys())
            rows = [
                {col: _to_jsonable(val) for col, val in zip(columns, row)}
                for row in (result.fetchmany(max_rows) if max_rows else result.fetchall())
            ]
        return columns, rows

    except SQLAlchemyError as exc:
        
        
        detail = str(getattr(exc, "orig", exc)).strip()
        raise QueryExecutionError(detail) from exc


def _singular_stem(token: str) -> str:


    lowered = token.lower()
    if len(lowered) >= 5 and lowered.endswith(("ches", "shes", "sses", "xes")):
        return lowered[:-2]          
    if len(lowered) >= 4 and lowered.endswith("s") and not lowered.endswith("ss"):
        return lowered[:-1]          
    return lowered


def find_items_by_name(name: str, limit: int = 0) -> Dict[str, Any]:


    tokens = [_singular_stem(t) for t in re.split(r"[^0-9a-zA-Z]+", name or "") if t]
    if not tokens:
        return {"rows": [], "truncated": False}


    _combined = (
        "lower(coalesce(name,'') || ' ' || coalesce(default_specification,'') "
        "|| ' ' || coalesce(category,''))"
    )


    spaced = f"regexp_replace({_combined}, '[^a-z0-9]+', ' ', 'g')"
    tight = f"regexp_replace({_combined}, '[^a-z0-9]+', '', 'g')"
    item_conditions = " AND ".join(
        f"({spaced} LIKE :tok{i} OR {tight} LIKE :tok{i})" for i in range(len(tokens))
    )


    _stock_combined = "lower(coalesce(s.item_name,''))"
    stock_spaced = f"regexp_replace({_stock_combined}, '[^a-z0-9]+', ' ', 'g')"
    stock_tight = f"regexp_replace({_stock_combined}, '[^a-z0-9]+', '', 'g')"
    stock_conditions = " AND ".join(
        f"({stock_spaced} LIKE :tok{i} OR {stock_tight} LIKE :tok{i})"
        for i in range(len(tokens))
    )

    params: Dict[str, Any] = {f"tok{i}": f"%{t.lower()}%" for i, t in enumerate(tokens)}


    sql_text = f"""
        SELECT item_code,
               name AS item,
               default_specification AS specs,
               default_unit_of_measurement AS uom,
               category AS item_category,
               is_active
        FROM items i
        WHERE ({item_conditions})
           OR EXISTS (
               SELECT 1 FROM stock s
               WHERE s.item_code = i.item_code AND ({stock_conditions})
           )
        ORDER BY item_code
    """
    if limit > 0:
        sql_text += " LIMIT :limit"
        params["limit"] = limit + 1

    try:
        with get_engine().connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            result = conn.execute(text(sql_text), params)
            columns = list(result.keys())
            rows = [
                {col: _to_jsonable(val) for col, val in zip(columns, row)}
                for row in result.fetchall()
            ]
    except SQLAlchemyError:
        return {"rows": [], "truncated": False}

    if limit <= 0:
        return {"rows": rows, "truncated": False}

    truncated = len(rows) > limit
    return {"rows": rows[:limit], "truncated": truncated}


def stock_branches(codes: List[str]) -> Dict[str, List[str]]:


    if not codes:
        return {}
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            rows = conn.execute(
                text(
                    "SELECT s.item_code, a.branch_code FROM stock s "
                    "JOIN v_branch_aliases a ON a.alias = s.branch "
                    "WHERE s.item_code = ANY(:codes) "
                    "GROUP BY 1, 2 ORDER BY 1, 2"
                ),
                {"codes": list(codes)},
            ).fetchall()
    except SQLAlchemyError:
        return {}
    held: Dict[str, List[str]] = {}
    for code, branch in rows:
        held.setdefault(code, []).append(branch)
    return held


def get_reorder_inputs(item_code: str, branch: str = "") -> Dict[str, Any]:


    out: Dict[str, Any] = {
        "item_code": item_code,
        "available_qty": None,
        "lead_time_days": None,
        "safety_days": None,
        "uom": None,
        "branches": [],
    }
    if not item_code:
        return out

    params: Dict[str, Any] = {"code": item_code}
    branch_filter = ""
    if branch:
        branch_filter = " AND branch ILIKE :branch"
        params["branch"] = f"%{branch}%"

    try:
        with get_engine().connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))

            row = conn.execute(
                text(f"""
                    SELECT SUM(available_qty) AS available_qty,
                           COUNT(*) AS branch_rows
                    FROM stock
                    WHERE item_code = :code{branch_filter}
                """),
                params,
            ).fetchone()
            if row and row[1]:
                out["available_qty"] = _to_jsonable(row[0])


            row = conn.execute(
                text("""
                    SELECT percentile_cont(0.5) WITHIN GROUP (
                               ORDER BY (purchase - required_d)
                           )
                    FROM purchases_data
                    WHERE item_code = :code
                      AND purchase IS NOT NULL
                      AND required_d IS NOT NULL
                      AND purchase >= required_d
                """),
                {"code": item_code},
            ).fetchone()
            if row and row[0] is not None:
                out["lead_time_days"] = _to_jsonable(row[0])

            row = conn.execute(
                text(
                    "SELECT default_unit_of_measurement FROM items "
                    "WHERE item_code = :code"
                ),
                {"code": item_code},
            ).fetchone()
            if row:
                out["uom"] = _to_jsonable(row[0])

            rows = conn.execute(
                text(f"""
                    SELECT branch, available_qty FROM stock
                    WHERE item_code = :code{branch_filter} ORDER BY branch
                """),
                params,
            ).fetchall()
            out["branches"] = [
                {"branch": _to_jsonable(r[0]), "available_qty": _to_jsonable(r[1])}
                for r in rows
            ]
    except SQLAlchemyError:
        return out

    return out


def get_purchase_history(item_code: str) -> List[Dict[str, Any]]:


    if not item_code:
        return []
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            rows = conn.execute(
                text("""
                    SELECT purchase AS purchase_date, SUM(qty) AS qty
                    FROM purchases_data
                    WHERE item_code = :code AND purchase IS NOT NULL
                    GROUP BY purchase
                    ORDER BY purchase
                """),
                {"code": item_code},
            ).fetchall()
    except SQLAlchemyError:
        return []

    return [
        {"purchase_date": _to_jsonable(r[0]), "qty": _to_jsonable(r[1])} for r in rows
    ]


def ping() -> bool:

    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
