import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field
from typing_extensions import Annotated

from backend.answer import facts as facts_mod
from backend.answer import reply as reply_mod
from backend.answer import verify

KINDS = ("fact", "cell", "context", "computation", "forecast")
FORMATS = ("auto", "plain", "thousands", "millions", "billions", "lakh", "crore", "percent")
SCALES = {"thousands": (Decimal(10**3), "thousand"), "millions": (Decimal(10**6), "million"),
          "billions": (Decimal(10**9), "billion"), "lakh": (Decimal(10**5), "lakh"),
          "crore": (Decimal(10**7), "crore")}

PLACEHOLDER = re.compile(r"\{([A-Za-z][A-Za-z0-9_]{0,15})\}")
_PERCENT_SOURCE = re.compile(r"pct|percent", re.I)
_PART_PREFIX = re.compile(r"^p(?:art)?\s*(\d+)\s*/\s*", re.I)
_IMPORT_MODULES = ("Imports", "Exports")
_PKR_MODULES = ("Stores", "Procurement")
_CURRENCY_WORDS = {"pkr": "PKR", "rs": "PKR", "rs.": "PKR", "rupees": "PKR", "usd": "USD",
                   "$": "USD", "eur": "EUR", "€": "EUR", "gbp": "GBP", "£": "GBP",
                   "cny": "CNY", "rmb": "CNY"}
_BEFORE = re.compile(r"(PKR|Rs\.?|rupees|USD|EUR|GBP|CNY|RMB|\$|€|£)\s*$", re.I)
_AFTER_WORD = re.compile(r"^\s*([A-Za-z]+\.?)")


class Figure(BaseModel):
    id: str = Field(description="The placeholder's name as written in the text, without "
                                "braces: f1, f2, ...")
    kind: Literal[KINDS] = Field(description=(
        "fact: a scope figure or column fact; cell: one value from a numbered row; context: "
        "a figure from the item's standing position; computation: the computed result; "
        "forecast: the forecast or reorder output."))
    part: int = Field(description="The part the figure comes from (1 on a one-part question).")
    fact: Optional[str] = Field(description=(
        "For kind fact, context, computation or forecast: the figure's name, one of those "
        "listed under FIGURES YOU MAY CITE; null for a cell."))
    row: Optional[int] = Field(description="For a cell: the row number as listed; else null.")
    column: Optional[str] = Field(description="For a cell: the column name; else null.")
    format: Literal[FORMATS] = Field(description=(
        "auto: the user's number-format preference, else the house convention; plain: the "
        "value with thousands separators; thousands/millions/billions/lakh/crore: the value "
        "in that scale, with the word; percent: a ratio shown as a percentage, or a percentage "
        "as it is."))
    decimals: Annotated[int, Field(ge=0, le=3)] = Field(description="Decimals shown, 0-3.")
    absolute: bool = Field(description=(
        "true writes the magnitude without a sign, when the words carry the direction "
        "(\"fell by {f1}\")."))


class Reply(BaseModel):

    headline: str = Field(description="The answer in one sentence, with {f1}-style "
                                      "placeholders where figures go.")
    bullets: List[reply_mod.Bullet] = Field(description=(
        "The rest of the answer, one point per bullet, figures as placeholders."))
    figures: List[Figure] = Field(description=(
        "One entry per placeholder used in the headline and bullets, and no other."))


@dataclass
class Source:
    part: int        
    kind: str        
    local: str       


@dataclass
class Catalogue:


    facts: Dict[str, Source] = field(default_factory=dict)
    parts: int = 1


def _complete(part: verify.Part) -> bool:
    return not part.scope.get("more_rows") and (part.facts or {}).get("complete", True)


def _scope_names(part: verify.Part) -> List[str]:
    s = part.scope
    out: List[str] = []
    if s.get("more_rows"):
        out.append("row_limit")
    elif s.get("row_count") is not None:
        out.append("row_count")
    if s.get("rows_omitted"):
        out.append("rows_omitted")
    if s.get("row_limit") is not None and not s.get("more_rows"):
        out.append("row_limit")
    if part.rows:
        out.append("rows_fetched")
    out.extend(f"total.{name}" for name in s.get("totals") or {})
    return out


def _column_names(part: verify.Part) -> Dict[str, List[str]]:

    complete = _complete(part)
    out: Dict[str, List[str]] = {"sum": [], "sum_by_unit": [], "min/max": [],
                                 "count/distinct": [], "nulls": []}
    for name, entry in ((part.facts or {}).get("columns") or {}).items():
        if entry.get("kind") == "number":
            by = entry.get("sum_by") or {}
            if complete and entry.get("sum") is not None:
                out["sum"].append(name)
            if complete and (entry.get("sum") is None or len(by.get("sums") or {}) > 1):
                out["sum_by_unit"].extend(f"{name}[{u}]" for u in (by.get("sums") or {})
                                          if u != "(none)")
            out["min/max"].append(name)
        if entry.get("kind") != "empty" and complete:
            out["count/distinct"].append(name)
            if entry.get("nulls"):
                out["nulls"].append(name)
    return out


def _part_names(part: verify.Part) -> List[Tuple[str, str]]:

    out = [("fact", n) for n in _scope_names(part)]
    cols = _column_names(part)
    out += [("fact", f"{c}.sum") for c in cols["sum"]]
    out += [("fact", f"{c.split('[', 1)[0]}.sum[{c.split('[', 1)[1]}") for c in cols["sum_by_unit"]]
    out += [("fact", f"{c}.{s}") for c in cols["min/max"] for s in ("min", "max")]
    out += [("fact", f"{c}.{s}") for c in cols["count/distinct"] for s in ("count", "distinct")]
    out += [("fact", f"{c}.nulls") for c in cols["nulls"]]
    out += [("context", f"context.{i}")
            for i, _ in enumerate(verify._context_numbers(part.context), start=1)]
    return out


def catalogue(parts: List[verify.Part]) -> Catalogue:


    multi = len(parts) > 1
    cat = Catalogue(parts=len(parts))
    for p, part in enumerate(parts):
        for kind, local in _part_names(part):
            cat.facts[f"p{p + 1}/{local}" if multi else local] = Source(p, kind, local)
    return cat


def _join(names: List[str], limit: int = 40) -> str:
    shown = ", ".join(names[:limit])
    return shown + (f", ... ({len(names) - limit} more)" if len(names) > limit else "")


def names_text(parts: List[verify.Part]) -> str:


    multi = len(parts) > 1
    lines = ["FIGURES YOU MAY CITE (anything else is refused). A fact is named as "
             "`<column>.<stat>` with the columns listed for that stat; a <path> leads to one "
             "number in that output as shown above (keys joined by dots, list positions as "
             "[0]); on a multi-part question every name starts with its part (`p2/...`)."]
    for p, part in enumerate(parts, start=1):
        pre = f"p{p}/" if multi else ""
        lines.append(f"Part {p}{' (' + part.description + ')' if multi and part.description else ''}:")
        scope = _scope_names(part)
        if scope:
            lines.append(f"  fact: {', '.join(pre + n for n in scope)}")
        cols = _column_names(part)
        entries = (part.facts or {}).get("columns") or {}
        every = list(entries)
        numbers = [c for c, e in entries.items() if e.get("kind") == "number"]

        def which(names):
            if names == every:
                return "every column"
            return "every number column" if names == numbers else _join(names)
        if cols["sum"]:
            lines.append(f"  fact {pre}<column>.sum: {which(cols['sum'])}")
        if cols["sum_by_unit"]:
            by_units: Dict[str, List[str]] = {}
            for entry in cols["sum_by_unit"]:
                column, unit = entry[:-1].split("[", 1)
                by_units.setdefault(column, []).append(unit)
            groups: Dict[Tuple[str, ...], List[str]] = {}
            for column, units in by_units.items():
                groups.setdefault(tuple(units), []).append(column)
            for units, columns in groups.items():
                lines.append(f"  fact {pre}<column>.sum[<unit>], units {', '.join(units)}: "
                             f"{which(columns)}")
        if cols["min/max"]:
            lines.append(f"  fact {pre}<column>.min / .max: {which(cols['min/max'])}")
        if cols["count/distinct"]:
            lines.append(f"  fact {pre}<column>.count / .distinct: {which(cols['count/distinct'])}")
        elif part.rows:
            lines.append("  no count, distinct or sum: more rows matched than were fetched")
        found = len(verify._context_numbers(part.context))
        if found:
            lines.append(f"  context: {pre}context.1 to {pre}context.{found}")
        outputs = [f"{pre}{root}.<path> ({kind})"
                   for root, value, kind in (("forecast", part.forecast, "forecast"),
                                             ("reorder", part.reorder, "forecast"),
                                             ("computation", part.computation, "computation"))
                   if value not in (None, {}, [])]
        if outputs:
            lines.append("  " + ", ".join(outputs))
        if part.rows:
            columns = list(part.rows[0].keys())
            lines.append(f"  cell (part {p}): rows 1-{len(part.rows)}; columns {_join(columns)}")
    return "\n".join(lines)


def _quantize(value: Decimal, decimals: int) -> Decimal:
    out = value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    return abs(out) if out == 0 else out


def format_number(value: Any, fmt: str, decimals: int, *, absolute: bool = False,
                  source: Optional[str] = None) -> str:

    number = Decimal(str(value))
    if absolute:
        number = abs(number)
    decimals = max(0, min(3, int(decimals)))
    if fmt == "percent":
        if not _PERCENT_SOURCE.search(source or ""):
            number *= 100
        return f"{_quantize(number, decimals):,.{decimals}f}%"
    if fmt in SCALES:
        factor, word = SCALES[fmt]
        return f"{_quantize(number / factor, decimals):,.{decimals}f} {word}"
    return f"{_quantize(number, decimals):,.{decimals}f}"


def _text_of(pref: Any) -> Tuple[str, str]:
    if isinstance(pref, dict):
        return str(pref.get("category") or ""), str(pref.get("text") or "")
    return str(getattr(pref, "category", "") or ""), str(getattr(pref, "text", pref) or "")


def auto_style(preferences: Any) -> Dict[str, Any]:


    text = " ".join(t for c, t in map(_text_of, preferences or [])
                    if c in ("number_format", "units_currency", "")).lower()
    scale = None
    if "lakh" in text and "crore" in text:
        scale = "lakh_crore"
    else:
        for word, fmt in (("crore", "crore"), ("lakh", "lakh"), ("billion", "billions"),
                          ("million", "millions"), ("thousand", "thousands")):
            if word in text:
                scale = fmt
                break
    decimals = None
    m = re.search(r"([0-3])\s*decimal", text)
    if m:
        decimals = int(m.group(1))
    elif re.search(r"no decimals|without decimals|whole numbers?", text):
        decimals = 0
    applies = "all" if re.search(r"\b(all|every)\s+(numbers|figures)\b|quantit", text) else "money"
    return {"scale": scale, "decimals": decimals, "applies": applies}


class FigureError(Exception):
    def __init__(self, kind: str, detail: str):
        super().__init__(detail)
        self.kind, self.detail = kind, detail


@dataclass
class Resolved:
    value: Decimal
    ref: str                       
    name: str                      
    money: bool = False
    currency: Optional[str] = None
    unit: Optional[str] = None     
    count: bool = False            
    module: Optional[str] = None
    companion: Optional[Tuple[Decimal, str]] = None   


def _module(part: verify.Part) -> Optional[str]:
    return (part.scope.get("source") or "").split(",")[0].strip() or None


def _default_currency(column: str, part: verify.Part) -> Optional[str]:
    if facts_mod._PKR.search(column):
        return "PKR"
    if _module(part) in _PKR_MODULES and not re.search(r"foreign|usd|eur|cny", column, re.I):
        return "PKR"
    return None


def _cell(fig: Dict[str, Any], parts: List[verify.Part], cat: Catalogue) -> Resolved:
    row, column, number = fig.get("row"), fig.get("column"), fig.get("part") or 1
    if row is None or not column:
        raise FigureError("bad_ref", "a cell needs both a row and a column")
    if not 1 <= int(number) <= len(parts):
        raise FigureError("bad_ref", f"there is no part {number}")
    part = parts[int(number) - 1]
    if not 1 <= int(row) <= len(part.rows):
        raise FigureError("bad_ref", f"row {row} was not among part {number}'s rows")
    data = part.rows[int(row) - 1]
    key = verify._column(data, column)
    if key is None:
        raise FigureError("bad_ref", f"row {row} has no column `{column}`")
    value = verify._dec(data[key]) if not isinstance(data[key], str) else None
    if value is None:
        raise FigureError("bad_ref", f"row {row} / {key} holds no number")
    prefix = f"p{number}/" if len(parts) > 1 else ""
    out = Resolved(value, f"{prefix}row {row} / {key}", key, module=_module(part))
    declared = (part.scope or {}).get("columns")
    how = facts_mod.reading(key, data.keys(), declared)
    if how["kind"] == "quantity":
        unit = data.get(how["unit_column"]) if how["unit_column"] else how["unit"]
        out.unit = facts_mod.unit_key(unit)
    elif how["kind"] in ("money", "price"):
        out.money = True
        if how["unit_column"] and facts_mod.unit_key(data.get(how["unit_column"])):
            out.currency = facts_mod.unit_key(data.get(how["unit_column"])).upper()
        elif how["unit"]:
            out.currency = how["unit"]
        else:
            out.currency = _default_currency(key, part)
        if out.currency and out.currency != "PKR":
            for name, cell in data.items():
                pkr = verify._dec(cell) if not isinstance(cell, str) else None
                other = facts_mod.reading(name, data.keys(), declared)
                if name != key and pkr is not None and other["kind"] == "money" \
                        and other["unit"] == "PKR":
                    out.companion = (pkr, f"{prefix}row {row} / {name}")
                    break
    elif how["kind"] == "count":
        out.count = True
    return out


def _fact(source: Source, name: str, parts: List[verify.Part]) -> Resolved:
    part = parts[source.part]
    try:
        if source.kind == "context":
            index = int(source.local.split(".")[1])
            value = verify._context_numbers(part.context)[index - 1]
            return Resolved(value, name.rsplit("context", 1)[0] + "context", source.local)
        values = verify.resolve(part, source.local)
    except (verify.RefError, IndexError, ValueError) as exc:
        raise FigureError("bad_ref", f"`{name}` holds nothing ({exc})")
    if len(values) != 1:
        raise FigureError("bad_ref", f"`{name}` is not one number")
    out = Resolved(values[0].number, name, source.local, module=_module(part))
    if source.kind != "fact":
        return out
    stat = re.match(r"^(?:total\.(?P<total>.+)|(?P<col>.+?)\.(?P<stat>count|nulls|distinct|"
                    r"min|max|sum)(?:\[(?P<unit>.+)\])?)$", source.local)
    if not stat:
        out.count = True                     
        return out
    column = stat.group("total") or stat.group("col")
    if stat.group("stat") in ("count", "nulls", "distinct"):
        out.count = True
        return out
    columns = (part.facts or {}).get("columns") or {}
    entry = columns.get(column) or {}
    by = entry.get("sum_by") or {}
    label = stat.group("unit") or entry.get("unit")
    label = label if label and label != "(none)" else None
    how = facts_mod.reading(column, columns.keys(), (part.scope or {}).get("columns"))
    if how["kind"] == "quantity":
        out.unit = label
    elif how["kind"] in ("money", "price"):
        out.money = True
        grouped = bool(by.get("column")) and by.get("column") == how["unit_column"]
        out.currency = ((label.upper() if grouped and label else None)
                        or how["unit"] or _default_currency(column, part))
    elif how["kind"] == "count":
        out.count = True
    return out


def _resolve(fig: Dict[str, Any], parts: List[verify.Part], cat: Catalogue) -> Resolved:
    kind = fig.get("kind")
    if kind not in KINDS:
        raise FigureError("bad_ref", f"kind `{kind}` is not one of {', '.join(KINDS)}")
    if kind == "cell":
        return _cell(fig, parts, cat)
    name = str(fig.get("fact") or "").strip().strip("`")
    if not name:
        raise FigureError("bad_ref", f"a {kind} figure needs its name in `fact`")
    
    prefix = _PART_PREFIX.match(name)
    index = int(prefix.group(1)) if prefix else int(fig.get("part") or 1)
    local = name[prefix.end():] if prefix else name
    if not 1 <= index <= len(parts):
        raise FigureError("bad_ref", f"there is no part {index}")
    canonical = f"p{index}/{local}" if len(parts) > 1 else local
    root = re.split(r"[.\[]", local, maxsplit=1)[0].lower()
    if root in ("forecast", "reorder", "computation"):
        family = "computation" if root == "computation" else "forecast"
        if kind != family:
            raise FigureError("bad_ref", f"`{name}` is a {family} figure, not a {kind} one")
        return _fact(Source(index - 1, family, local), canonical, parts)
    source = cat.facts.get(canonical)
    if source is None:
        raise FigureError("bad_ref", f"`{name}` is not a figure of this answer; use one of "
                          "those listed under FIGURES YOU MAY CITE")
    if source.kind != kind:
        raise FigureError("bad_ref", f"`{name}` is a {source.kind} figure, not a {kind} one")
    return _fact(source, canonical, parts)


def _choose(fig: Dict[str, Any], r: Resolved, style: Dict[str, Any]) -> Tuple[str, int, bool]:

    fmt, decimals = fig.get("format") or "auto", int(fig.get("decimals") or 0)
    if fmt != "auto":
        return fmt, decimals, False
    if style["decimals"] is not None:
        decimals = style["decimals"]
    if _PERCENT_SOURCE.search(r.name):
        return "percent", decimals, False
    scale = style["scale"] if (r.money or (style["applies"] == "all" and not r.count)) else None
    if scale == "lakh_crore":
        scale = "crore" if abs(r.value) >= 10**7 else "lakh" if abs(r.value) >= 10**5 else "plain"
    if scale and scale != "plain":
        return scale, max(decimals, 1) if style["decimals"] is None else decimals, False
    if r.money and r.module in _IMPORT_MODULES:
        if r.currency == "PKR":
            return "millions", max(decimals, 1), False
        return "plain", decimals, r.companion is not None
    return "plain", decimals, False


def _after_unit(after: str) -> Optional[str]:
    m = _AFTER_WORD.match(after)
    return m.group(1) if m else None


_TYPED_PERCENT = re.compile(r"^(%|\s*percent\b|\s*per cent\b)", re.I)


def _write_one(fig: Dict[str, Any], r: Resolved, style: Dict[str, Any], before: str, after: str,
               numbers: List[Dict[str, str]]) -> Tuple[str, int]:


    fmt, decimals, companion = _choose(fig, r, style)
    
    
    companion = companion or (fmt != "percent" and r.money and r.module in _IMPORT_MODULES
                              and r.currency not in (None, "PKR"))
    shown = format_number(r.value, fmt, decimals, absolute=bool(fig.get("absolute")), source=r.name)
    swallow = 0
    typed = _TYPED_PERCENT.match(after)
    if fmt == "percent" and typed:
        swallow = typed.end()
    elif fmt in SCALES:
        typed = re.match(rf"\s*{SCALES[fmt][1]}s?\b", after, re.I)
        swallow = typed.end() if typed else 0
    after = after[swallow:]
    numbers.append({"text": shown, "origin": "cell" if " / " in r.ref else "fact", "ref": r.ref})
    out = shown
    if r.unit:
        word = _after_unit(after)
        if word and verify.canon_unit(word) == verify.canon_unit(r.unit):
            pass
        elif word and word.lower().rstrip(".") in verify._UNIT_OF_WORD:
            raise FigureError("unit_mismatch",
                              f"the figure is in {r.unit}, not {word}; write no unit after it")
        else:
            out = f"{out} {r.unit}"
    if r.money and r.currency and fmt != "percent":
        typed = _BEFORE.search(before)
        if typed:
            if _CURRENCY_WORDS.get(typed.group(1).lower(), typed.group(1).upper()) != r.currency:
                raise FigureError("unit_mismatch", f"the figure is in {r.currency}, not "
                                  f"{typed.group(1)}; write no currency before it")
        else:
            out = f"{r.currency} {out}"
    if companion and r.companion:
        pkr = format_number(r.companion[0], "millions", 1)
        numbers.append({"text": pkr, "origin": "cell", "ref": r.companion[1]})
        out = f"{out} (approx. PKR {pkr})"
    return out, swallow


def _as_dict(reply: Any) -> Dict[str, Any]:
    if isinstance(reply, BaseModel):
        return reply.model_dump()
    return dict(reply or {})


def render(reply: Any, parts: List[verify.Part],
           preferences: Any = None) -> Tuple[Optional[Dict[str, Any]], verify.Result]:


    result = verify.Result()
    reply = _as_dict(reply)
    cat = catalogue(parts)
    style = auto_style(preferences)
    figs: Dict[str, Dict[str, Any]] = {}
    for fig in reply.get("figures") or []:
        fig = _as_dict(fig)
        fid = str(fig.get("id") or "").strip().strip("{}")
        if fid in figs:
            result.fail("bad_ref", "{" + fid + "}", "the same placeholder is listed twice")
        figs[fid] = fig
    pieces = reply_mod.written_text(reply)
    used = [m.group(1) for piece in pieces for m in PLACEHOLDER.finditer(piece)]
    for fid in dict.fromkeys(used):
        if fid not in figs:
            result.fail("unknown_placeholder", "{" + fid + "}",
                        "this placeholder is not listed in figures")
    for fid in figs:
        if fid not in used:
            result.fail("unused_placeholder", "{" + fid + "}",
                        "this figure is listed but placed nowhere in the text")
    resolved: Dict[str, Resolved] = {}
    for fid in dict.fromkeys(used):
        if fid in figs:
            try:
                resolved[fid] = _resolve(figs[fid], parts, cat)
            except FigureError as exc:
                result.fail(exc.kind, "{" + fid + "}", exc.detail)
    if not result.ok:
        return None, result

    numbers: List[Dict[str, str]] = []

    def write(piece: str) -> str:
        out, last = [], 0
        for m in PLACEHOLDER.finditer(piece):
            out.append(piece[last:max(last, m.start())])
            last = m.end()
            try:
                text, swallow = _write_one(figs[m.group(1)], resolved[m.group(1)], style,
                                           "".join(out), piece[m.end():], numbers)
                out.append(text)
                last += swallow
            except FigureError as exc:
                result.fail(exc.kind, m.group(0), exc.detail)
                out.append(m.group(0))
        out.append(piece[last:])
        return "".join(out)

    shown = {"headline": write(str(reply.get("headline") or "")),
             "bullets": [{"lens": _as_dict(b).get("lens"), "text": write(str(_as_dict(b).get("text") or ""))}
                         for b in reply.get("bullets") or []],
             "numbers": numbers}
    if not result.ok:
        return None, result
    return shown, result


def check(reply: Any, parts: List[verify.Part], question: str, preferences: Any = None, *,
          window: Optional[dict] = None,
          today: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], verify.Result]:


    shown, result = render(reply, parts, preferences)
    if shown is None:
        return None, result
    again = verify.check_sources(shown, parts, question, preferences, window=window, today=today)
    return (shown if again.ok else None), again
