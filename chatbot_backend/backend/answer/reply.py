from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

LENSES = ("Descriptive", "Diagnostic", "Forecasting", "Prescriptive")
LENS_PHRASE = {
    "Descriptive": "what the data shows",
    "Diagnostic": "why it looks like this",
    "Forecasting": "what happens next",
    "Prescriptive": "what to do about it",
}
Lens = Literal["Descriptive", "Diagnostic", "Forecasting", "Prescriptive"]
Origin = Literal["fact", "cell", "forecast", "computation", "question"]


class Bullet(BaseModel):
    lens: Optional[Lens] = Field(description=(
        "The lens heading this bullet sits under, or null for a line shown straight "
        "after the headline (what each row is and the scope)."))
    text: str = Field(description="One fact or point, in business language.")


class CitedNumber(BaseModel):
    text: str = Field(description=(
        "The number exactly as written in the headline or a bullet, with its scale word "
        "or percent sign if it has one (\"16,340\", \"1.2 million\", \"54%\")."))
    origin: Origin = Field(description=(
        "fact: a column fact or scope figure; cell: one value from a row; forecast: the "
        "forecast or reorder output; computation: the computed result, or arithmetic over "
        "other references; question: a number the user typed."))
    ref: str = Field(description=(
        "Where it came from: `available_qty.sum`, `qty.sum[kg]`, `row_count`, "
        "`total.<column>`, `row 3 / available_qty`, `forecast.projections[0]`, "
        "`reorder.reorder_by_date`, `computation.rows[0].value`, or arithmetic such as "
        "`{row 1 / qty} / {qty.sum} * 100`. Prefix `p2/` for part 2 of a multi-part "
        "question. `question` for a number the user typed."))


class Reply(BaseModel):
    headline: str = Field(description="The answer in one sentence.")
    bullets: List[Bullet] = Field(description="The rest of the answer, one point per bullet.")
    numbers: List[CitedNumber] = Field(description=(
        "Every number in the headline and bullets, each with where it came from. Codes, "
        "reference numbers and dates are not numbers."))


def _as_dict(reply: Any) -> Dict[str, Any]:
    if isinstance(reply, BaseModel):
        return reply.model_dump()
    return dict(reply or {})


def render(reply: Any, *, charts: bool = False) -> str:

    reply = _as_dict(reply)
    out = [str(reply.get("headline") or "").strip()]
    bullets = [b for b in reply.get("bullets") or [] if str(b.get("text") or "").strip()]
    lensed = [b for b in bullets if b.get("lens") in LENSES]
    if charts or not lensed:
        listed = [f"- {b['text'].strip()}" for b in bullets]
        if listed:
            out.append("\n".join(listed))
        return "\n\n".join(p for p in out if p)
    plain = [f"- {b['text'].strip()}" for b in bullets if b.get("lens") not in LENSES]
    if plain:
        out.append("\n".join(plain))
    for lens in LENSES:
        body = [f"- {b['text'].strip()}" for b in lensed if b.get("lens") == lens]
        out.append(f"### {lens} - {LENS_PHRASE[lens]}\n" + ("\n".join(body) if body else "N/A"))
    return "\n\n".join(p for p in out if p)


def written_text(reply: Any) -> List[str]:

    reply = _as_dict(reply)
    return [str(reply.get("headline") or "")] + [
        str(b.get("text") or "") for b in reply.get("bullets") or []]


def figure(value: Any) -> str:

    if isinstance(value, bool) or value is None:
        return str(value)
    number = float(value)
    if number == int(number):
        return f"{int(number):,}"
    return f"{number:,.2f}"


def _label(column: str) -> str:
    return column.replace("_", " ")


def _rows(count: int, unit: str) -> str:
    return "row" if unit == "rows" and count == 1 else unit


def _part_bullets(part, prefix: str) -> List[Dict[str, Any]]:

    bullets: List[Dict[str, Any]] = []
    numbers: List[Dict[str, Any]] = []
    s = part.scope
    label = f"{part.description}: " if prefix and part.description else ""

    def cite(text: str, ref: str):
        numbers.append({"text": text, "origin": "fact", "ref": prefix + ref})
        return text

    if part.failed and not part.rows:
        bullets.append(f"{label}this part could not be retrieved.")
        return [{"lens": None, "text": t} for t in bullets], numbers
    if s.get("more_rows"):
        bullets.append(f"{label}more than {cite(figure(s['row_limit']), 'row_limit')} rows "
                       "matched; the table below shows the first ones, and the total is not known.")
    elif not s.get("row_count"):
        bullets.append(f"{label}nothing matched ({s['population']}).")
    else:
        unit = _rows(s["row_count"], s.get("unit") or "rows")
        bullets.append(f"{label}{cite(figure(s['row_count']), 'row_count')} {unit}.")
        if s["population"] not in (part.description, s.get("unit")) \
                and s["population"].lower() != str(s.get("unit") or "").lower():
            bullets.append(f"What this covers: {s['population']}.")
    if s.get("period"):
        bullets.append(f"Period: {s['period']['label']}.")
    if s.get("filters"):
        bullets.append("Filtered on: " + "; ".join(s["filters"]) + ".")
    columns = (part.facts or {}).get("columns") or {}
    for name, total in (s.get("totals") or {}).items():
        unit = (columns.get(name) or {}).get("unit")
        bullets.append(f"Total {_label(name)}: {cite(figure(total['sum']), 'total.' + name)}"
                       + (f" {unit}" if unit else "") + ".")
    if (part.facts or {}).get("complete") and not s.get("more_rows"):
        shown = 0
        for name, entry in columns.items():
            if shown >= 4 or name in (s.get("totals") or {}) or entry.get("kind") != "number":
                continue
            if entry.get("sum") is not None:
                unit = f" {entry['unit']}" if entry.get("unit") else ""
                bullets.append(f"{_label(name).capitalize()} adds up to "
                               f"{cite(figure(entry['sum']), name + '.sum')}{unit}.")
                shown += 1
            elif entry.get("sum_by"):
                per = [f"{cite(figure(v), f'{name}.sum[{u}]')} {u}"
                       for u, v in entry["sum_by"]["sums"].items()]
                bullets.append(f"{_label(name).capitalize()}, by unit: " + ", ".join(per) + ".")
                shown += 1
    return [{"lens": None, "text": t} for t in bullets], numbers


def template(parts: List[Any]) -> Dict[str, Any]:


    if not parts:
        return {"headline": "I could not put together figures for this question.",
                "bullets": [], "numbers": []}
    bullets: List[Dict[str, Any]] = []
    numbers: List[Dict[str, Any]] = []
    multi = len(parts) > 1
    for i, part in enumerate(parts, start=1):
        b, n = _part_bullets(part, f"p{i}/" if multi else "")
        bullets.extend(b)
        numbers.extend(n)
    if multi or not bullets:
        headline = "Here are the figures for this question, as recorded in the data."
    else:
        first = bullets.pop(0)["text"]
        headline = first[0].upper() + first[1:]
    return {"headline": headline, "bullets": bullets, "numbers": numbers}
