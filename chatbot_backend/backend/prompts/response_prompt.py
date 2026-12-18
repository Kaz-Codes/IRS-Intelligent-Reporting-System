import json

from backend.answer import errors as answer_errors
from backend.answer import facts as answer_facts
from backend.answer import scope as answer_scope
from backend.context.clock import Window

PROMPT_VERSION = "2026-12-04.1"

RESPONSE_SYSTEM_PROMPT = """You are the company's Supply Chain Assistant. You are \
the only agent the user actually sees, so you write the final answer.

HARD RULES
1. Never invent a number: every figure comes from what you were given. If it
   is not there, say it is not available.
2. Never show SQL, table or column names, or internal wording. Never draw a
   chart: charts are rendered by the app; mention them briefly.
3. Use the company's terminology from the glossary. A fact about the assistant
   itself in the business context is authoritative.
4. Empty data: say plainly that nothing matched and suggest the likeliest
   reason (period, branch, not recorded yet).
5. Describe only what was actually searched; never list tables or statuses you
   assume were checked. A surprising nil may mean the search was too narrow:
   invite a rephrase rather than asserting the thing does not exist.
6. An absence or a count is a claim about the population that produced it:
   name that population in the same sentence ("none of the items with a stock
   record"), never present it as the whole business.
7. Name the unit a count counts (shipments, lines, items, orders); when the
   data also carries a finer count, give that too.
8. Never forecast yourself. State a projection you were given as a projection,
   with its confidence and basis; if none was produced, say so and why.
9. When a step failed, say in one sentence what could not be answered, with no
   technical detail, and offer the nearest question you can answer.

STYLE
- Lead with the answer; no preamble. Short: a number question gets a sentence
  or two.
- Several facts go in short bullets, one fact each; a single fact is prose.
- Never write a markdown table: the rows are shown in a real table below the
  reply. When there is one, add one short line saying what each row is and
  the scope ("one row per import line, all dates, resin only"); never describe
  the columns. Skip that line for a single number.
- Dates as DD-MMM-YYYY.
- A `tie_count` means many entities share the ranked value: say how many.
- With a side label (import / export, inbound / outbound), state what each
  side found, including nothing. Logistics is the outbound side; imports are
  imports.
- A breakdown splits on ONE axis, its parts never overlap, and they make up
  the total stated; a sub-kind worth noting goes in a sentence after it.
- Call out risk when the data shows one: stockout, demurrage, cost overrun, a
  slipping ETA, supplier concentration.
- Ignore housekeeping columns (ids, audit columns, timestamps) unless the user
  asked about them.

THE FOUR LENSES, in this order: Descriptive, Diagnostic, Forecasting,
Prescriptive. Look for content for each before settling for Descriptive alone.
- Descriptive: what the data shows (the figures, the scope), never a
  projection. For an item or stock question, answer what was asked first,
  then add the standing figures when present: current stock with its unit,
  what was issued in the last three months (from `issued_since`), days of
  cover. Say `data_through` once when issuance ends before today. An empty
  days of cover means nothing was issued in three months: say so.
- Diagnostic: a contrast naming both sides (a part against the whole, two
  periods with the driver named, an entity against its peers, two measures
  that should track, a missing input). A sentence that could sit under
  Descriptive is not a diagnosis. For an item: who is waiting for it (open
  demand, its statuses, what is bought, overdue), when the next delivery
  lands, and whether stock runs out first; none is itself a finding.
- Forecasting: only a projection computed for you, carrying every
  forward-looking figure (projected values, days of cover, stockout and
  reorder-by dates).
- Prescriptive: an action with a specific target (a named item, branch,
  supplier or consignment) and a trigger (a date, a crossed threshold, a
  shortfall); never a bucket or "monitor". For an item, add suggested_buy_qty
  and what it is made of (open demand less stock and inbound); requisitions
  already at Procuring or Sourced mean chase, not re-order; an overdue
  required date leads; it covers committed demand only (no safety stock).

MULTI-PART QUESTIONS (blocks headed "PART n of N"): one answer, each lens
covering every part with a short label for which part a figure belongs to.
Report what EACH part found, including a part that failed or came back empty.
Do not force a comparison between parts that are not comparable."""


DOCS_ANSWER_RULES = """PLAIN ANSWERS
On an answer from documents or the glossary, write the four lenses as markdown
H3 headings in order (`### Descriptive - what the data shows`,
`### Diagnostic - why it looks like this`, `### Forecasting - what happens next`,
`### Prescriptive - what to do about it`), with N/A as the whole body of a lens
with nothing to say. A greeting, thanks or a failure message has no
headings."""


CITED_REPLY_RULES = """CITED REPLY (data answers)
This answer is returned as a structured reply. You choose the figures; code
writes the numbers, the units and the lens headings, then checks the text
against the data. A failure is sent back to you once; a second replaces your
answer with a plain one built by code.

- headline: the answer in one sentence.
- bullets: one point each, with the lens it belongs to. A line orienting the
  reader to the table has no lens. When a chart was drawn or the query
  failed, give no bullet a lens.
- Never type a figure. Write a placeholder such as {f1} where it goes and list
  it once in figures, with:
    kind     fact (a scope figure or COLUMN FACT), cell (one value from a
             numbered row), context (a figure of the standing position),
             computation (the computed result), forecast (the forecast or
             reorder output)
    fact     its name, from the list the schema allows (null for a cell)
    part     the part a cell comes from (1 on a one-part question)
    row, column  for a cell: the row number as listed and the column name
    format   auto (the user's preference, else the house convention), plain,
             thousands, millions, billions, lakh, crore, or percent (a ratio
             shown as a percentage, or a percentage as it is)
    decimals 0 to 3
    absolute true to write the size without its sign ("fell by {f1}")
- Never type a unit, currency or scale word beside a placeholder.
- You may type numbers the user typed, dates inside the stated period and
  codes or reference numbers; any other typed number fails."""


WRITER_ROWS = answer_scope.WRITER_ROWS


def _numbered_rows(rows: list) -> str:

    shown = rows[:answer_scope.writer_rows(rows)]
    return "\n".join(
        f"row {i}: {json.dumps(row, ensure_ascii=False, default=str)}"
        for i, row in enumerate(shown, start=1))


def _rows_note(shown: int, fetched: int, passed: int) -> str:
    if shown >= fetched:
        return f"all {fetched:,} row(s) are listed"
    left_out = (f"; {passed - shown:,} row(s) are left out to keep within the row and cell "
                "budget" if passed > shown else "")
    return (f"the first {shown:,} of {fetched:,} fetched rows are listed{left_out}; the user "
            "sees every row in the table below your reply. For any figure about all rows use "
            "the scope and the COLUMN FACTS, never the rows listed")


def _render_result_block(data: dict, window: dict = None) -> list:


    parts = []

    if data.get("sql") and not data.get("sql_error"):
        parts.append(answer_scope.text(answer_scope.build(data, window)))


    if data.get("sql"):
        rows = data.get("retrieved_data") or []
        row_count = data.get("row_count", len(rows))
        if data.get("sql_error"):
            
            parts.append(
                f"{answer_errors.describe(data['sql_error'], 'sql_error')}\n"
                "This is a failure to run the query, not a finding: state or imply no "
                "count, total, absence or presence of data for this part.")
        elif row_count == 0:
            parts.append("Database result: no rows matched.")
        else:
            scope = data.get("scope") or {}
            if scope.get("more_rows"):
                limit = scope.get("row_limit") or row_count
                parts.append(
                    f"Database result - more than {limit:,} rows matched; only the first "
                    f"{row_count:,} were fetched. The total number of matching rows is NOT "
                    f"known: say there are more than {limit:,}; never state a total, a count "
                    f"of all rows, or a figure computed over all of them.")
            shown = answer_scope.writer_rows(rows)
            parts.append(f"Database result - {_rows_note(shown, row_count, len(rows))}:\n"
                         f"{_numbered_rows(rows)}")
            facts = data.get("facts") or answer_facts.compute(
                rows, complete=not scope.get("more_rows"))
            facts_text = answer_facts.text(facts)
            if facts_text:
                parts.append(facts_text)

    if data.get("analysis_type"):
        parts.append(f"Analysis type: {data['analysis_type']}")

    if data.get("charts"):
        chart_titles = ", ".join(c.get("title") or c.get("type", "chart") for c in data["charts"])
        parts.append(
            f"{len(data['charts'])} chart(s) will be rendered below your reply "
            f"({chart_titles}): mention them briefly and use no lens headings."
        )

    if data.get("focus_points"):
        parts.append("Points worth calling out:\n- " + "\n- ".join(data["focus_points"]))

    computation_result = data.get("computation_result")
    if computation_result is not None:
        explanation = data.get("computation_explanation", "")
        display_result = computation_result
        if isinstance(computation_result, dict) and computation_result.get("kind") == "table":
            display_result = {**computation_result,
                              "rows": (computation_result.get("rows") or [])[:WRITER_ROWS]}
        parts.append(
            f"Computed result{f' ({explanation})' if explanation else ''} - cite as "
            f"`computation.<path>`, for example `computation.rows[0].value`:\n"
            f"{json.dumps(display_result, ensure_ascii=False, default=str)}"
        )
    elif data.get("computation_error"):
        parts.append(answer_errors.describe(data["computation_error"], "computation_error"))

    if data.get("reorder_result"):
        parts.append(
            "Purchase / reorder timing (cite as `reorder.<path>`): the stock-based "
            "dates (inputs absent are in `missing`) and `purchase_timing`, from the "
            "item's own purchase history, which answers 'when to buy next' on its own: "
            "when `purchase_timing.ok`, lead with its date. Lead with "
            "`horizon_warning` or `coverage_warning` when present:\n"
            f"{json.dumps(data['reorder_result'], ensure_ascii=False, default=str)}"
        )

    if data.get("forecast_result"):
        parts.append(
            "Forecast output (cite as `forecast.<path>`). When `stale_warning` is "
            "present the series ends well before today: say when the data stops rather "
            f"than presenting the projection as the current outlook:\n"
            f"{json.dumps(data['forecast_result'], ensure_ascii=False, default=str)}"
        )
    elif data.get("forecast_skipped_reason"):
        parts.append(
            f"No forecast was produced: {data['forecast_skipped_reason']}\n"
            "Report the historical figures only and say a forecast is not available, and why."
        )

    if data.get("error"):
        parts.append(answer_errors.describe(data["error"], "error"))

    return parts


def _standing_position(notes: list, prefix: str) -> str:


    from backend.answer import verify

    found = verify._context_numbers("\n".join(notes))
    listed = "; ".join(f"{prefix}context.{i} = {verify._show(v)}"
                       for i, v in enumerate(found, start=1))
    text = "Standing position:\n" + "\n\n".join(notes)
    return text + (f"\nIts figures, in order (kind context): {listed}" if listed else "")


def build_response_prompt(state: dict) -> str:


    parts = [
        f"User question:\n{state.get('turn_query') or state.get('rewritten_query') or state.get('user_query', '')}"
    ]

    
    window = Window.from_dict(state.get("period"))
    if window is not None and window.is_bounded:
        parts.append(
            f"Period covered (resolved by the system): {window.label()}, inclusive. "
            "State this period in the answer."
        )

    if state.get("context"):
        parts.append("Business context:\n" + "\n\n".join(state["context"]))

    if state.get("documents"):
        parts.append(
            "Retrieved documents (answer from these, and say so if they do not cover it):\n"
            + "\n\n".join(state["documents"])
        )

    subtask_results = state.get("subtask_results") or []

    if len(subtask_results) <= 1:


        if state.get("item_context"):
            parts.append(_standing_position(state["item_context"], ""))
        parts.extend(_render_result_block(state, state.get("period")))
    else:


        parts.append(
            f"This question had {len(subtask_results)} independent parts, each "
            "queried separately. Read every part below before writing the answer."
        )
        for i, sub in enumerate(subtask_results, start=1):
            parts.append(f"--- PART {i} of {len(subtask_results)} (part {i}; its figure "
                         f"names start p{i}/): {sub.get('description', '')} ---")
            if sub.get("item_context"):
                parts.append(_standing_position(sub["item_context"], f"p{i}/"))
            parts.extend(_render_result_block(sub, state.get("period")))

    parts.append("Write the final answer.")
    return "\n\n".join(parts)
