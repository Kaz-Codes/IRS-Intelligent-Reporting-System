import datetime
import json
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Tuple

from backend.answer import facts as facts_mod
from backend.answer import reply as reply_mod
from backend.answer import scope as scope_mod


WRITER_ROWS = scope_mod.WRITER_ROWS

SCALES = {"thousand": 10**3, "k": 10**3, "million": 10**6, "mn": 10**6, "billion": 10**9,
          "bn": 10**9, "lakh": 10**5, "lakhs": 10**5, "lac": 10**5, "lacs": 10**5,
          "crore": 10**7, "crores": 10**7}

UNIT_WORDS = {
    "kg": ("kg", "kgs", "kilogram", "kilograms", "kilo", "kilos"),
    "tonne": ("t", "ton", "tons", "tonne", "tonnes", "mt"),
    "pcs": ("pcs", "pc", "piece", "pieces", "nos"),
    "set": ("set", "sets"),
    "litre": ("l", "ltr", "ltrs", "litre", "litres", "liter", "liters"),
    "metre": ("m", "mtr", "mtrs", "metre", "metres", "meter", "meters"),
    "gram": ("g", "gm", "gram", "grams"),
}
_UNIT_OF_WORD = {w: canon for canon, words in UNIT_WORDS.items() for w in words}

CONVERSIONS = {("kg", "tonne"): Decimal("0.001"), ("tonne", "kg"): Decimal(1000)}

_SCALE_RE = "|".join(sorted(SCALES, key=len, reverse=True))
_UNIT_RE = "|".join(sorted({re.escape(w) for w in _UNIT_OF_WORD}, key=len, reverse=True))
_NUMBER = re.compile(
    r"(?<![\w./-])(-?)(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w/]|[.,]\d|-\w)")
_PCT = re.compile(r"\s?(%|percent\b|per cent\b)", re.I)
_SCALE = re.compile(rf"\s?({_SCALE_RE})\b", re.I)
_UNIT = re.compile(rf"\s?({_UNIT_RE})\b(?!-)", re.I)
_CURRENCY_TIGHT = re.compile(r"(Rs\.?|PKR|USD|EUR|GBP|\$|€|£)(?=\d)")
_SUFFIX_TIGHT = re.compile(rf"(\d)({_SCALE_RE}|{_UNIT_RE})\b", re.I)

_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_DATE_PATTERNS = (
    ("dmy", re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[-\s/]+{_MON}[-\s,/]+(\d{{4}})\b", re.I)),
    ("mdy", re.compile(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I)),
    ("iso", re.compile(r"\b(\d{4})-(\d{2})-(\d{2})(?:[T ][\d:.]+)?\b")),
    ("slash", re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")),
    ("ym", re.compile(r"\b(\d{4})-(\d{2})\b(?!-)")),
    ("my", re.compile(rf"\b{_MON}[-\s,]+(\d{{4}})\b", re.I)),
)
_RANGE_JOIN = re.compile(r"^\s*(?:to|through|till|until|and|–|—|-)\s*$", re.I)
_IDENTIFIER_COLUMN = re.compile(r"(^|_)(id|code|ref|reference|no|number|mo)$|_ref_|code_", re.I)


@dataclass
class Part:

    rows: List[dict] = field(default_factory=list)       
    facts: Dict[str, Any] = field(default_factory=dict)
    scope: Dict[str, Any] = field(default_factory=dict)  
    forecast: Any = None
    reorder: Any = None
    computation: Any = None
    context: str = ""
    charts: bool = False
    failed: bool = False
    description: str = ""
    passed: int = 0          


@dataclass
class Result:
    failures: List[Dict[str, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures

    @property
    def kinds(self) -> List[str]:
        return list(dict.fromkeys(f["kind"] for f in self.failures))

    def fail(self, kind: str, text: str, detail: str) -> None:
        self.failures.append({"kind": kind, "text": text, "detail": detail})


def part_from(data: Dict[str, Any], window: Optional[dict] = None) -> Part:

    rows = list(data.get("retrieved_data") or [])
    facts = data.get("facts") or facts_mod.compute(
        rows, complete=not (data.get("scope") or {}).get("more_rows"))
    return Part(
        rows=rows[:scope_mod.writer_rows(rows)], facts=facts, scope=scope_mod.build(data, window),
        forecast=data.get("forecast_result") or None, reorder=data.get("reorder_result") or None,
        computation=data.get("computation_result"),
        context="\n".join(data.get("item_context") or []), charts=bool(data.get("charts")),
        failed=bool(data.get("sql_error") or data.get("error")) or not data.get("sql"),
        description=data.get("description", ""), passed=int(data.get("row_count", len(rows)) or 0))


def parts_from_state(state: Dict[str, Any]) -> List[Part]:

    window = state.get("period")
    results = state.get("subtask_results") or []
    if len(results) <= 1:
        return [part_from(state, window)]
    return [part_from(r, window) for r in results]


@dataclass
class Stated:
    raw: str          
    value: Decimal    
    decimals: int
    scale: int
    pct: bool
    unit: Optional[str]
    text: str         
    start: int = 0

    @property
    def key(self) -> Tuple[str, int, bool]:
        return (self.raw.lstrip("-"), self.scale, self.pct)


def _prepare(text: str) -> str:
    text = _CURRENCY_TIGHT.sub(r"\1 ", text or "")
    return _SUFFIX_TIGHT.sub(r"\1 \2", text)


def _month(word: str) -> int:
    return _MONTHS[word.lower()[:3]]


def _safe_date(y: int, m: int, d: int) -> Optional[datetime.date]:
    try:
        return datetime.date(y, m, d)
    except ValueError:
        return None


def _month_end(y: int, m: int) -> datetime.date:
    first_next = datetime.date(y + (m == 12), m % 12 + 1, 1)
    return first_next - datetime.timedelta(days=1)


def dates_in(text: str) -> Tuple[List[Tuple[int, int, datetime.date, datetime.date, bool]], str]:


    found = []
    chars = list(text or "")
    for kind, pattern in _DATE_PATTERNS:
        for m in pattern.finditer("".join(chars)):
            g = m.groups()
            first = last = None
            month_only = False
            if kind == "dmy":
                first = _safe_date(int(g[2]), _month(g[1]), int(g[0]))
            elif kind == "mdy":
                first = _safe_date(int(g[2]), _month(g[0]), int(g[1]))
            elif kind == "iso":
                first = _safe_date(int(g[0]), int(g[1]), int(g[2]))
            elif kind == "slash":
                first = _safe_date(int(g[2]), int(g[1]), int(g[0]))
            elif kind == "ym" and 1 <= int(g[1]) <= 12:
                first, month_only = _safe_date(int(g[0]), int(g[1]), 1), True
            elif kind == "my":
                first, month_only = _safe_date(int(g[1]), _month(g[0]), 1), True
            if first is None:
                continue
            last = _month_end(first.year, first.month) if month_only else first
            found.append((m.start(), m.end(), first, last, month_only))
            for i in range(m.start(), m.end()):
                chars[i] = " "
    found.sort()
    return found, "".join(chars)


def numbers_in(text: str) -> List[Stated]:

    _, masked = dates_in(_prepare(text))
    out = []
    for m in _NUMBER.finditer(masked):
        sign, digits = m.group(1), m.group(2)
        raw = digits.replace(",", "")
        end = m.end()
        pct = scale = None
        unit = None
        tail = _PCT.match(masked, end)
        if tail:
            pct, end = True, tail.end()
        else:
            tail = _SCALE.match(masked, end)
            if tail:
                scale, end = SCALES[tail.group(1).lower()], tail.end()
        tail = _UNIT.match(masked, end)
        if tail and not pct:
            unit, end = _UNIT_OF_WORD[tail.group(1).lower()], tail.end()
        try:
            value = Decimal(raw)
        except InvalidOperation:
            continue
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        out.append(Stated(raw=sign + raw, value=value, decimals=decimals, scale=scale or 1,
                          pct=bool(pct), unit=unit, text=masked[m.start():end].strip(),
                          start=m.start()))
    return out


def _plain_numbers(text: str) -> set:
    return {s.raw.lstrip("-") for s in numbers_in(text or "")}


class RefError(Exception):
    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind, self.detail = kind, detail


@dataclass
class Value:
    number: Decimal
    unit: Optional[str] = None    
    capped: bool = False          


def _dec(value: Any) -> Optional[Decimal]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value.replace(",", "").strip())
        except InvalidOperation:
            return None
    return None


def canon_unit(unit: Any) -> Optional[str]:
    if unit is None:
        return None
    word = str(unit).strip().lower().rstrip(".")
    if not word:
        return None
    if word in _UNIT_OF_WORD:
        return _UNIT_OF_WORD[word]
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def _column(mapping: Dict[str, Any], name: str) -> Optional[str]:
    name = name.strip().strip("`'\"")
    if name in mapping:
        return name
    lowered = {k.lower(): k for k in mapping}
    return lowered.get(name.lower())


def _leaves(obj: Any, out: List[Decimal]) -> List[Decimal]:
    if isinstance(obj, dict):
        for v in obj.values():
            _leaves(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _leaves(v, out)
    else:
        d = _dec(obj) if not isinstance(obj, str) else None
        if d is not None:
            out.append(d)
    return out


def _walk(obj: Any, path: str) -> Any:
    for name, index in re.findall(r"\.?([A-Za-z_][\w ]*)|\[(\d+)\]", path):
        if name:
            if not isinstance(obj, dict):
                raise RefError("bad_ref", f"`{path}` does not exist")
            key = _column(obj, name)
            if key is None:
                raise RefError("bad_ref", f"`{name}` does not exist")
            obj = obj[key]
        else:
            if not isinstance(obj, (list, tuple)) or int(index) >= len(obj):
                raise RefError("bad_ref", f"index [{index}] does not exist")
            obj = obj[int(index)]
    return obj


def _values(obj: Any) -> List[Value]:
    if isinstance(obj, (dict, list, tuple)):
        found = _leaves(obj, [])
        if not found:
            raise RefError("bad_ref", "it holds no number")
        return [Value(v) for v in found]
    d = _dec(obj)
    if d is None:
        raise RefError("bad_ref", "it holds no number")
    return [Value(d)]


_FACT = re.compile(r"^(.+?)\.(count|nulls|distinct|min|max|sum)(?:\s*\[\s*(.+?)\s*\]|\.(\w+))?$", re.I)
_CELL = re.compile(r"^row\s*#?\s*(\d+)\s*(?:[/.,:|]\s*(.+))?$", re.I)


def _row_unit(row: dict, column: str, declared: Optional[dict] = None) -> Optional[str]:
    how = facts_mod.reading(column, row.keys(), declared)
    if how["kind"] != "quantity":
        return None
    if how["unit_column"]:
        return canon_unit(row.get(how["unit_column"]))
    return canon_unit(how["unit"]) if how["unit"] else None


def _cell(part: Part, number: int, column: Optional[str]) -> List[Value]:
    if not 1 <= number <= len(part.rows):
        raise RefError("bad_ref", f"row {number} was not among the rows shown")
    row = part.rows[number - 1]
    if not column:
        return _values(row)
    key = _column(row, column)
    if key is None:
        raise RefError("bad_ref", f"row {number} has no column `{column}`")
    return [Value(v.number, _row_unit(row, key, (part.scope or {}).get("columns")))
            for v in _values(row[key])]


def _fact(part: Part, ref: str) -> List[Value]:
    s, f = part.scope, part.facts or {}
    capped = bool(s.get("more_rows"))
    name = re.sub(r"^(scope|facts?)[.:]\s*", "", ref.strip(), flags=re.I).strip("` ")
    low = name.lower().replace(" ", "_")
    if low in ("row_count", "count", "rows", "count_of_rows"):
        return [Value(Decimal(s.get("row_count") or 0), capped=capped)]
    if low in ("rows_omitted", "row_limit"):
        if s.get(low) is None:
            raise RefError("bad_ref", f"`{name}` is not set for this result")
        return [Value(Decimal(s[low]))]
    if low in ("rows_fetched", "rows_shown", "rows_passed"):
        return [Value(Decimal(part.passed or len(part.rows)))]
    if low == "context":
        found = _context_numbers(part.context)
        if not found:
            raise RefError("bad_ref", "the standing position holds no number")
        return [Value(v) for v in found]
    total = re.match(r"^totals?\.(.+)$", name, re.I)
    if total:
        key = _column(s.get("totals") or {}, total.group(1))
        if key is None:
            raise RefError("bad_ref", f"no total `{total.group(1)}`")
        unit = canon_unit(((f.get("columns") or {}).get(key) or {}).get("unit"))
        return [Value(_dec(s["totals"][key]["sum"]), unit, capped)]
    m = _FACT.match(name)
    if not m:
        raise RefError("bad_ref", f"`{ref}` is not a fact")
    column, stat = m.group(1), m.group(2).lower()
    per_unit = m.group(3) or m.group(4)
    columns = f.get("columns") or {}
    key = _column(columns, column)
    if key is None:
        raise RefError("bad_ref", f"no column `{column}` in the facts")
    entry = columns[key]
    incomplete = capped or not f.get("complete", True)
    if stat in ("count", "nulls", "distinct"):
        return [Value(Decimal(entry.get(stat) or 0), capped=incomplete and stat != "nulls")]
    if stat in ("min", "max"):
        d = _dec(entry.get(stat))
        if d is None:
            raise RefError("bad_ref", f"`{key}.{stat}` is not a number")
        return [Value(d, canon_unit(entry.get("unit")))]
    by = entry.get("sum_by") or {}
    if per_unit:
        sums = by.get("sums") or {}
        unit_key = _column(sums, per_unit)
        if unit_key is None:
            raise RefError("bad_ref", f"no sum of `{key}` in {per_unit}")
        return [Value(_dec(sums[unit_key]), canon_unit(unit_key), incomplete)]
    if entry.get("sum") is None:
        if by:
            raise RefError("mixed_units", f"`{key}` is held in several units "
                           f"({', '.join(by.get('sums') or {})}); give each unit's sum")
        raise RefError("bad_ref", f"`{key}` is not summed")
    return [Value(_dec(entry["sum"]), canon_unit(entry.get("unit")), incomplete)]


def _context_numbers(text: str) -> List[Decimal]:
    out = []
    for s in numbers_in(text or ""):
        out.append(-s.value if s.raw.startswith("-") else s.value)
    return out


def _path_ref(part: Part, ref: str) -> List[Value]:
    root, _, rest = ref.strip().partition(".")
    sources = {"forecast": part.forecast, "reorder": part.reorder, "computation": part.computation}
    head = re.match(r"^(forecast|reorder|computation)(.*)$", ref.strip(), re.I)
    if not head:
        raise RefError("bad_ref", f"`{ref}` is not a reference")
    source = sources[head.group(1).lower()]
    if source in (None, {}, []):
        raise RefError("bad_ref", f"there is no {head.group(1).lower()} output")
    return _values(_walk(source, head.group(2)))


def resolve(part: Part, ref: str) -> List[Value]:

    ref = ref.strip().strip("`")
    cell = _CELL.match(ref)
    if cell:
        return _cell(part, int(cell.group(1)), cell.group(2))
    if re.match(r"^(forecast|reorder|computation)\b", ref, re.I):
        return _path_ref(part, ref)
    return _fact(part, ref)


def _evaluate(part: Part, expression: str) -> Value:
    tokens = re.findall(r"\{[^}]*\}|\d+(?:\.\d+)?|[-+*/()]", expression)
    if "".join(tokens).replace(" ", "") != re.sub(r"\s+", "", expression):
        raise RefError("bad_ref", f"`{expression}` is not arithmetic over references")
    position = 0
    capped = False

    def operand() -> Decimal:
        nonlocal position, capped
        token = tokens[position]
        position += 1
        if token == "(":
            value = expr()
            if position >= len(tokens) or tokens[position] != ")":
                raise RefError("bad_ref", "unbalanced brackets")
            position += 1
            return value
        if token == "-":
            return -operand()
        if token.startswith("{"):
            found = resolve(part, token[1:-1])
            if len(found) != 1:
                raise RefError("bad_ref", f"{token} is not one number")
            capped = capped or found[0].capped
            return found[0].number
        return Decimal(token)

    def term() -> Decimal:
        nonlocal position
        value = operand()
        while position < len(tokens) and tokens[position] in "*/":
            op = tokens[position]
            position += 1
            right = operand()
            if op == "/" and right == 0:
                raise RefError("bad_ref", "division by zero")
            value = value * right if op == "*" else value / right
        return value

    def expr() -> Decimal:
        nonlocal position
        value = term()
        while position < len(tokens) and tokens[position] in "+-":
            op = tokens[position]
            position += 1
            value = value + term() if op == "+" else value - term()
        return value

    if not tokens:
        raise RefError("bad_ref", "empty arithmetic")
    try:
        result = expr()
    except IndexError:
        raise RefError("bad_ref", f"`{expression}` is incomplete")
    if position != len(tokens):
        raise RefError("bad_ref", f"`{expression}` is not arithmetic over references")
    return Value(result, None, capped)


def _citation_values(parts: List[Part], ref: str) -> List[Value]:

    ref = (ref or "").strip()
    named = re.match(r"^p(?:art)?\s*(\d+)\s*[/:]\s*(.*)$", ref, re.I)
    if named:
        index = int(named.group(1))
        if not 1 <= index <= len(parts):
            raise RefError("bad_ref", f"there is no part {index}")
        candidates, ref = [parts[index - 1]], named.group(2)
    else:
        candidates = parts
    errors = []
    found: List[Value] = []
    for part in candidates:
        try:
            found.extend([_evaluate(part, ref)] if "{" in ref else resolve(part, ref))
        except RefError as exc:
            errors.append(exc)
    if found:
        return found
    mixed = [e for e in errors if e.kind == "mixed_units"]
    raise mixed[0] if mixed else errors[0] if errors else RefError("bad_ref", "nothing to read")


def _rounds_to(value: Decimal, stated: Stated) -> bool:
    q = abs(value) / Decimal(stated.scale)
    exp = Decimal(1).scaleb(-stated.decimals)
    return any(q.quantize(exp, rounding=mode) == stated.value for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN))


def _matches(stated: Stated, value: Value) -> Optional[str]:

    number = value.number
    if stated.unit and value.unit and stated.unit != value.unit:
        factor = CONVERSIONS.get((value.unit, stated.unit))
        if factor is None:
            return "unit_mismatch"
        number = number * factor
    tries = [number, number * 100] if stated.pct else [number]
    return None if any(_rounds_to(n, stated) for n in tries) else "mismatch"


def _states_unit(piece: str, unit: str) -> bool:
    words = UNIT_WORDS.get(unit, (unit, unit + "s"))
    convertible = [u for (r, u) in CONVERSIONS if r == unit]
    for word in [*words, *(w for u in convertible for w in UNIT_WORDS[u])]:
        if re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", piece, re.I):
            return True
    return False


def _identifiers(parts: List[Part]) -> set:
    found = set()
    for part in parts:
        for row in part.rows:
            for column, value in row.items():
                if isinstance(value, str) and re.fullmatch(r"\s*\d+\s*", value):
                    found.add(value.strip())
                elif _dec(value) is not None and not isinstance(value, bool) \
                        and _IDENTIFIER_COLUMN.search(column):
                    found.add(str(value))
    return found


def _scope_text(part: Part) -> str:
    s = part.scope
    bits = [str(s.get("population") or ""), str(s.get("grain") or ""), part.description,
            *map(str, s.get("filters") or []), *map(str, s.get("notes") or []),
            *(f"{i.get('parameter')} {i.get('value')}" for i in s.get("ignored") or [])]
    if s.get("period"):
        bits.append(str(s["period"].get("label") or ""))
    return " ".join(bits)


def _iso(value: Any) -> Optional[datetime.date]:
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        found, _ = dates_in(value)
        return found[0][2] if found else None
    return None


def _known_dates(parts: List[Part], extra_text: Iterable[str]) -> set:
    known = set()

    def walk(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                walk(v)
        else:
            d = _iso(obj)
            if d:
                known.add(d)
    for part in parts:
        walk(part.rows)
        walk(part.forecast)
        walk(part.reorder)
        walk(part.computation)
    for text in [*extra_text, *(p.context for p in parts), *(_scope_text(p) for p in parts)]:
        for item in dates_in(text or "")[0]:
            known.update({item[2], item[3]})
    return known


def _windows(parts: List[Part], window: Optional[dict]) -> List[Tuple[datetime.date, datetime.date]]:
    out = []
    for period in [window, *(p.scope.get("period") for p in parts)]:
        if period and period.get("start") and period.get("end"):
            try:
                out.append((datetime.date.fromisoformat(str(period["start"])[:10]),
                            datetime.date.fromisoformat(str(period["end"])[:10])))
            except ValueError:
                continue
    return out


def _check_dates(result: Result, piece: str, parts, windows, known, today) -> None:
    piece = _prepare(piece)
    found, _ = dates_in(piece)
    i = 0
    while i < len(found):
        start, end, first, last, month = found[i]
        ranged = False
        if i + 1 < len(found) and _RANGE_JOIN.match(piece_between(piece, end, found[i + 1][0])):
            _, end2, _, last2, _ = found[i + 1]
            ranged, last, end = True, last2, end2
        text = piece[start:end]
        if ranged:
            ok = (any((first, last) == w for w in windows)
                  or (first in known and last in known)
                  or any(w[0] <= first and last <= w[1] for w in windows if month))
            if not ok:
                label = (" or ".join(f"{a:%d-%b-%Y} to {b:%d-%b-%Y}" for a, b in windows)
                         or "no period")
                result.fail("period", text, f"the period resolved for this question is {label}")
            i += 2
            continue
        inside = any(w[0] <= first and last <= w[1] for w in windows)
        in_data = (first in known or last in known
                   or (month and any(first <= d <= last for d in known)))
        if not (inside or in_data or first == today):
            kind = "period" if month and windows else "date"
            result.fail(kind, text, "this date is neither in the period nor in the data")
        i += 1


def piece_between(text: str, a: int, b: int) -> str:
    return text[a:b] if 0 <= a <= b <= len(text) else ""


def check_sources(reply: Any, parts: List[Part], question: str, preferences: Any, *,
                  window: Optional[dict] = None, today: Optional[str] = None) -> Result:

    result = Result()
    if reply is None:
        result.fail("bad_ref", "", "no reply")
        return result
    reply = reply.model_dump() if hasattr(reply, "model_dump") else dict(reply)
    prefs = " ".join(p.get("text", "") if isinstance(p, dict) else str(p)
                     for p in (preferences or []))
    free = _plain_numbers(question) | _plain_numbers(prefs)
    for part in parts:
        free |= _plain_numbers(_scope_text(part))
    identifiers = _identifiers(parts)
    try:
        today_date = datetime.date.fromisoformat(str(today)[:10]) if today else datetime.date.today()
    except ValueError:
        today_date = datetime.date.today()
    windows = _windows(parts, window)
    known = _known_dates(parts, [question, prefs])
    known_years = {d.year for d in known} | {a.year for a, _ in windows} | {
        b.year for _, b in windows} | {today_date.year}

    citations = []
    for c in reply.get("numbers") or []:
        c = c.model_dump() if hasattr(c, "model_dump") else dict(c)
        stated = numbers_in(str(c.get("text") or ""))
        if stated:
            citations.append((stated[0], c))

    for piece in reply_mod.written_text(reply):
        _check_dates(result, piece, parts, windows, known, today_date)
        for stated in numbers_in(piece):
            bare = stated.raw.lstrip("-")
            if bare in identifiers or (bare in free and stated.scale == 1 and not stated.pct):
                continue
            mine = [c for s, c in citations if s.key == stated.key]
            if not mine:
                if (stated.decimals == 0 and stated.scale == 1 and not stated.pct
                        and "," not in stated.text and 1990 <= int(stated.value) <= 2100):
                    if int(stated.value) in known_years:
                        continue
                result.fail("uncited", stated.text, "this number is not cited")
                continue
            _check_cited(result, piece, stated, mine, parts, question, prefs)
    return result


def _check_cited(result: Result, piece: str, stated: Stated, citations: list,
                 parts: List[Part], question: str, prefs: str) -> None:
    problems = []
    for citation in citations:
        origin = str(citation.get("origin") or "").lower()
        ref = str(citation.get("ref") or "")
        if origin == "question" or ref.strip().lower() == "question":
            if stated.raw.lstrip("-") in _plain_numbers(question) | _plain_numbers(prefs):
                return
            problems.append(("bad_ref", "the user did not type this number"))
            continue
        try:
            values = _citation_values(parts, ref)
        except RefError as exc:
            problems.append((exc.kind, exc.detail))
            continue
        kinds = []
        for value in values:
            kind = _matches(stated, value)
            if kind is None:
                if value.capped:
                    problems.append(("total_on_capped", "more rows matched than were fetched, "
                                     "so no total, count or sum over them is known"))
                    break
                if value.unit and not stated.unit and not _states_unit(piece, value.unit):
                    problems.append(("unit_missing", f"a quantity in {value.unit}; say the unit "
                                     "in the same bullet"))
                    break
                return
            kinds.append(kind)
        else:
            kind = "unit_mismatch" if "unit_mismatch" in kinds and "mismatch" not in kinds else "mismatch"
            shown = ", ".join(_show(v.number) for v in values[:3])
            problems.append((kind, f"`{ref}` holds {shown}" + (" ..." if len(values) > 3 else "")))
    kind, detail = problems[0] if problems else ("bad_ref", "no usable citation")
    result.fail(kind, stated.text, detail)


def _show(value: Decimal) -> str:
    return f"{value.normalize():f}" if value == value.to_integral() else f"{value:f}"


def check(reply: Any, rows: Any, facts: Any, scope: Any, question: str, preferences: Any = None, *,
          window: Optional[dict] = None, today: Optional[str] = None,
          extras: Optional[List[Dict[str, Any]]] = None) -> Result:


    if isinstance(scope, list):
        rows_l, facts_l, scope_l = rows, facts, scope
    else:
        rows_l, facts_l, scope_l = [rows], [facts], [scope]
    extras = extras or [{} for _ in scope_l]
    parts = [Part(rows=list(r or [])[:scope_mod.writer_rows(list(r or []))], facts=f or facts_mod.compute(r or []),
                  passed=len(r or []),
                  scope=s or {}, forecast=e.get("forecast"), reorder=e.get("reorder"),
                  computation=e.get("computation"), context=e.get("context", ""),
                  description=e.get("description", ""))
             for r, f, s, e in zip(rows_l, facts_l, scope_l, extras)]
    return check_sources(reply, parts, question, preferences, window=window, today=today)


def feedback(result: Result) -> str:

    lines = ["Your reply failed the figure check. Each line is a number as you wrote it and "
             "why it failed:"]
    for f in result.failures:
        lines.append(f"- {f['kind']}: \"{f['text']}\" - {f['detail']}")
    lines.append("Correct each one: cite it with a reference that holds it, state its unit, "
                 "or leave it out. Return the whole reply again.")
    return "\n".join(lines)


def summary(result: Result) -> str:
    return json.dumps(result.kinds)
