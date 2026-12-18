import re
from difflib import get_close_matches
from typing import Dict, List, Optional, Tuple

from backend.tools.tools import _mask_string_literals, strip_sql_noise


MAX_CHECKABLE_VOCABULARY = 25


FREE_TEXT_HINTS = ("name", "detail", "description", "remark", "item_name",
                   "customer", "supplier", "transporter", "works", "origin",
                   "city", "address", "number", "no", "ref", "code")


def _vocabularies(profile: Dict) -> Dict[str, Dict[str, List[str]]]:

    out: Dict[str, Dict[str, List[str]]] = {}
    for table, entry in (profile.get("tables") or {}).items():
        for column, values in (entry.get("vocabularies") or {}).items():
            if len(values) > MAX_CHECKABLE_VOCABULARY:
                continue
            if any(h in column.lower() for h in FREE_TEXT_HINTS):
                continue
            out.setdefault(column, {})[table] = [
                str(v["value"]) for v in values if v.get("value") is not None
            ]
    return out


_EQ = re.compile(r"(?:(\w+)\.)?(\w+)\s*=\s*'([^']*)'")
_IN = re.compile(r"(?:(\w+)\.)?(\w+)\s+IN\s*\(([^)]*)\)", re.IGNORECASE)
_LITERAL = re.compile(r"'([^']*)'")


def _exists_in_db(column: str, value: str, tables: List[str]) -> bool:


    if not tables:
        return False
    try:
        from sqlalchemy import text

        from backend.config import get_engine

        with get_engine().connect() as conn:
            for table in tables:
                
                
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) or \
                   not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", column):
                    continue
                hit = conn.execute(
                    text(
                        f"SELECT 1 FROM {table} WHERE {column} = :v LIMIT 1"
                    ),
                    {"v": value},
                ).first()
                if hit:
                    return True
    except Exception:
        
        return True
    return False


def check_literals(sql: str, profile: Dict) -> List[str]:

    vocab = _vocabularies(profile)
    problems: List[str] = []
    seen: set = set()

    def examine(column: str, literal: str) -> None:
        key = (column.lower(), literal)
        if key in seen or not literal:
            return
        seen.add(key)

        tables = vocab.get(column.lower()) or vocab.get(column)
        if not tables:
            return


        every = {v for values in tables.values() for v in values}
        if literal in every:
            return


        if _exists_in_db(column, literal, list(tables.keys())):
            return

        lowered = {v.lower(): v for v in every}
        if literal.lower() in lowered:
            problems.append(
                f"`{column} = '{literal}'` is the wrong CASE - the stored value "
                f"is '{lowered[literal.lower()]}'. Postgres `=` is "
                f"case-sensitive, so this matches zero rows."
            )
            return

        near = get_close_matches(literal, sorted(every), n=3, cutoff=0.6)
        listing = ", ".join(f"'{v}'" for v in sorted(every)[:12])
        if len(every) > 12:
            listing += ", ..."
        suggestion = f" Did you mean {' or '.join(repr(n) for n in near)}?" if near else ""
        problems.append(
            f"`{column} = '{literal}'` matches NOTHING - '{literal}' is not a "
            f"value of {column}. The values that exist are: {listing}.{suggestion}"
        )

    for alias, column, literal in _EQ.findall(sql):
        examine(column, literal)
    for alias, column, body in _IN.findall(sql):
        for literal in _LITERAL.findall(body):
            examine(column, literal)

    return problems


_SUM = re.compile(r"\bSUM\s*\(\s*(?:DISTINCT\s+)?(?:(\w+)\.)?(\w+)\s*\)", re.IGNORECASE)


def check_sums(sql: str, profile: Dict, threshold: float = 0.6) -> List[str]:

    patchy: Dict[str, float] = {}
    for entry in (profile.get("tables") or {}).values():
        for column, rate in (entry.get("patchy") or {}).items():
            
            patchy[column.lower()] = min(patchy.get(column.lower(), 1.0), rate)

    problems: List[str] = []
    for _alias, column in _SUM.findall(sql):
        rate = patchy.get(column.lower())
        if rate is not None and rate < threshold:
            problems.append(
                f"`SUM({column})` covers only {rate * 100:.0f}% of rows - "
                f"{column} is NULL on the rest and SUM skips them silently, so "
                f"the total will look like a total over everything when it is "
                f"not. Either return COUNT({column}) alongside it so the answer "
                f"can say how many rows the total covers, or count records "
                f"instead if that is what was asked."
            )
    return problems


def check_distinct(sql: str) -> List[str]:

    if not re.search(r"\bSELECT\s+DISTINCT\b", sql, re.IGNORECASE):
        return []
    
    if re.search(r"\b(?:COUNT|SUM|AVG|STRING_AGG|ARRAY_AGG)\s*\(\s*DISTINCT",
                 sql, re.IGNORECASE):
        return []
    return [
        "`SELECT DISTINCT` on a listing query DELETES REAL RECORDS: two "
        "different records that happen to agree on every selected column "
        "collapse into one, silently, and the count comes out short. If you "
        "need the rows, drop DISTINCT, or select the row's own id so genuinely "
        "separate records stay separate."
    ]


_FULL_JOIN = re.compile(r"\bFULL\s+(?:OUTER\s+)?JOIN\b", re.IGNORECASE)
_RIGHT_JOIN = re.compile(r"\bRIGHT\s+(?:OUTER\s+)?JOIN\b", re.IGNORECASE)
_CROSS_JOIN = re.compile(r"\bCROSS\s+JOIN\b", re.IGNORECASE)


def check_joins(sql: str) -> List[str]:


    problems: List[str] = []

    if _FULL_JOIN.search(sql):
        problems.append(
            "`FULL OUTER JOIN` keeps the unmatched rows of BOTH sides, so a "
            "filtered set joined to an unfiltered table returns that whole "
            "table. This exact query shape returned 4,776 rows - every item in "
            "the company - when the honest answer was 15. Anchor the query on "
            "the side the question is about and LEFT JOIN the rest, or filter "
            "BOTH sides on the same material before combining them. If you "
            "genuinely need two independent result sets, UNION ALL them with a "
            "literal label column saying which side each row came from."
        )

    if _RIGHT_JOIN.search(sql):
        problems.append(
            "`RIGHT JOIN` keeps every row of the RIGHT-hand table, including "
            "those matching nothing on the left - so the table you are joining "
            "TO decides the row count, not the one you are asking about. Swap "
            "the operands and use LEFT JOIN, which makes the anchor table "
            "obvious to anyone reading it."
        )

    if _CROSS_JOIN.search(sql):
        problems.append(
            "`CROSS JOIN` multiplies both sides together. It is legitimate only "
            "against a single-row helper (a date window, a constant). Against "
            "anything else it is a cartesian product - give the join an ON "
            "condition."
        )

    return problems


_RAW_EMPTY = re.compile(
    r"(?<![a-z_])available_qty\s*(?:<=\s*0|<\s*1|=\s*0)\b", re.IGNORECASE
)
_STOCK_TABLE = re.compile(r"\b(?:FROM|JOIN)\s+stock\b", re.IGNORECASE)
_OOS_VIEWS = re.compile(
    r"\bv_(?:out_of_stock_by_branch|item_stock_position)\b",
    re.IGNORECASE,
)


def check_out_of_stock(sql: str) -> List[str]:


    if not _RAW_EMPTY.search(sql) or not _STOCK_TABLE.search(sql):
        return []
    if _OOS_VIEWS.search(sql):
        
        
        return []
    return [
        "You computed empty stock by hand (`available_qty <= 0` against "
        "`stock`) instead of reading the view that defines out of stock. Use "
        "`v_out_of_stock_by_branch`: one row per item per branch with nothing "
        "available there (join v_branch_aliases on alias = branch for the "
        "branch code). An item out at several branches is counted at each."
    ]


_CLOCK_WORD_RE = re.compile(
    r"\b(current_date|current_timestamp|current_time|localtimestamp|localtime"
    r"|interval|make_interval)\b",
    re.IGNORECASE,
)
_CLOCK_CALL_RE = re.compile(
    r"\b(now|clock_timestamp|statement_timestamp|transaction_timestamp|timeofday)\s*\(",
    re.IGNORECASE,
)

_ONE_ARG_AGE_RE = re.compile(r"\bage\s*\(\s*[^,()]+\)", re.IGNORECASE)

_CLOCK_LITERAL_RE = re.compile(r"'\s*(now|today|tomorrow|yesterday)\s*'", re.IGNORECASE)


def check_clock_use(sql: str) -> List[str]:


    statement = strip_sql_noise(sql or "")
    masked = _mask_string_literals(statement)
    found: List[str] = []

    def add(name: str) -> None:
        if name not in found:
            found.append(name)

    for match in _CLOCK_WORD_RE.finditer(masked):
        add(match.group(1).upper())
    for match in _CLOCK_CALL_RE.finditer(masked):
        add(match.group(1).upper() + "()")
    if _ONE_ARG_AGE_RE.search(masked):
        add("AGE() with one argument")
    for match in _CLOCK_LITERAL_RE.finditer(statement):
        add(f"'{match.group(1).lower()}'")
    return found


def stale_window_dates(sql: str, previous: Optional[Dict], current: Optional[Dict]) -> List[str]:


    from datetime import date, timedelta

    def bounds(period):
        if not period or not period.get("start") or not period.get("end"):
            return None
        return date.fromisoformat(period["start"]), date.fromisoformat(period["end"])

    old, new = bounds(previous), bounds(current)
    if old is None or new is None or old == new:
        return []
    start, end_exclusive = new[0], new[1] + timedelta(days=1)
    statement = strip_sql_noise(sql or "")
    found = []
    for bound in (old[0], old[1], old[1] + timedelta(days=1)):
        text = bound.isoformat()
        if (bound < start or bound > end_exclusive) and f"'{text}'" in statement \
                and text not in found:
            found.append(text)
    return found


def inspect(sql: str, profile: Optional[Dict] = None) -> Tuple[List[str], List[str]]:


    if not sql or not sql.strip():
        return [], []

    if profile is None:
        try:
            from backend.metadata.data_profile import get_profile

            profile = get_profile()
        except Exception:
            return [], []


    blocking = check_literals(sql, profile) + check_joins(sql) + check_out_of_stock(sql)
    advisory = check_sums(sql, profile) + check_distinct(sql)
    return blocking, advisory


def as_hint(problems: List[str]) -> str:

    if not problems:
        return ""
    body = "\n".join(f"  - {p}" for p in problems)
    return (
        "Your query was checked before running and these problems were found:\n"
        f"{body}\n"
        "Rewrite it to address each one. Where a real value is listed above, use "
        "one of those rather than guessing another, or drop the filter if the "
        "question did not ask for it. Do not work around a problem by widening "
        "the query - the point is to answer the question that was asked."
    )
