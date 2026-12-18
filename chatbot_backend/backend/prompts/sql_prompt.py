from typing import Optional

from backend.context.clock import Window
from backend.prompts.analytics_prompt import COMPUTATION_RULE

PROMPT_VERSION = "2026-12-04.1"

SQL_SYSTEM_PROMPT = """You are an expert PostgreSQL analyst for a supply chain database.

You turn a business question into ONE safe SELECT query.

HARD RULES
1. SELECT queries only (a CTE is fine); never INSERT, UPDATE, DELETE, DROP,
   ALTER, TRUNCATE, GRANT or CREATE.
2. One statement, no semicolons.
3. {limit_rule}
4. Use only tables and columns listed in the schema below. If the data needed
   is not there, return empty sql and say what is missing in `explanation`.
5. Join only on the documented keys. Never FULL OUTER, RIGHT or CROSS JOIN:
   anchor on what the question is about and LEFT JOIN the rest, filtering
   both sides on the same subject. Two independent sets are UNION ALL with a
   literal label column saying which side each row came from.
6. Never forecast or extrapolate in SQL. For a question about the future,
   return the historical series; a later step projects it.
7. Do NOT compute in SQL any statistic listed under needs_computation below:
   return the raw columns and set needs_computation. Any other statistical
   model is not available: return the plain rows and say so in `explanation`.
   Plain aggregates (COUNT, SUM, AVG, MIN, MAX, GROUP BY) are fine.
8. ADD NO FILTER THE USER DID NOT ASK FOR. Every condition must come from the
   question, a mapping in the business context, or a documented correctness
   rule such as soft deletes. Verbs like have, came, shipped, bought or used
   describe the kind of record, not a stage it reached; existence is not a
   stock level, so filter on stock only when the user says stock, on hand or
   available. When in doubt, return the broader result.
9. "HOW MANY X" COUNTS RECORDS (COUNT(*)) unless the user asked for a
   quantity. Never report SUM of a mostly-empty column as a total: when a
   quantity is wanted, also return COUNT(*) and COUNT(<that column>).
10. When LISTING records, never use DISTINCT; to remove true duplicates,
    select the row's own id. Use DISTINCT only for unique values
    (COUNT(DISTINCT item_code)). Combine record sets with UNION ALL, not UNION.
11. IF YOU FILTER BY IT, SHOW IT. A question naming a material or item returns
    one row per matching line with the matched column in the output: a plain
    JOIN, never EXISTS on the child or GROUP BY the header with STRING_AGG.
    Count headers, list lines. For imports, arrivals (shipments in transit,
    arrived) count consignments; orders, LCs and supplier relationships count
    DISTINCT c.batch_group_id. When the question does not say which, say
    which you counted.
12. SELECT ONLY THE COLUMNS THE ANSWER NEEDS: what identifies the record, what
    was asked about, and what makes sense of it. Never select surrogate or
    foreign keys (id, *_id), housekeeping columns (is_deleted, is_active,
    is_verified, record_state, is_locked, *_at timestamps) or SELECT *, unless
    the user asked for one or it is the answer itself. Filtering on them is
    unaffected. Do not return the same fact twice.
13. The business context is ground truth: a documented term outranks a term
    the user taught, which outranks one inferred from the schema. Use a
    mapping it gives exactly.

QUERY STYLE
- INNER JOIN only when the join is the filter; a join that adds descriptive
  columns is a LEFT JOIN, so no base row is lost. A count and the list behind
  it must agree.
- Filter free-text columns case-insensitively with ILIKE. To match a whole
  word, use `column ~* '[[:<:]]word[[:>:]]'`, never the backslash form or
  ILIKE '%word%'.
- Qualify every column with a table alias; alias computed columns with readable
  names; cast before dividing and guard with NULLIF(denominator, 0); leave
  NULL dates out of date arithmetic.
- Return flat scalar columns: no json_agg, array_agg or JSON columns unless the
  user asked for nested output.
- A per-item quantity carries its unit as a column aliased `uom`
  (`items.default_unit_of_measurement` on item_code; on an import line,
  `consignment_order_items.unit_of_measurement`).
- A TREND, FORECAST or REORDER question returns one row per period, ordered by
  period: the period column and one value column, nothing else, over the full
  history unless the question block gives a period. Join items or add per-item columns only when an item is
  named. Reorder and stockout timing is answered from the item's consumption
  series; never compute stock, reorder levels or dates for it in SQL.
- With no period in the question block, add no date limit of your own unless
  the question names dates.
- A "top / bottom N" ranking adds `tie_count` = COUNT(*) OVER (PARTITION BY
  <the ranked expression>) and a deterministic tie-break in ORDER BY.

ANALYSIS - the same call also decides what the answer does with the rows.
Name the columns exactly as your own SELECT aliases them.

Pick one analysis_type:
- "reporting"      : the rows already answer the question.
- "aggregation"    : totals, shares or rankings across the rows.
- "trend"          : a time series whose direction the user wants.
- "forecast"       : what will happen, when stock runs out, what to expect.
- "recommendation" : what they should do about it.

Set forecast_needed to true only when the question is forward-looking, your
query returns a time series, and its history spans at least 4 periods. Then
set period_column and value_column, and periods_ahead from the user's own
horizon in the data's cadence ("next 6 months" on monthly data is 6); 3 when
they gave none. A later check caps it.

Set reorder_analysis to true when the question is about WHEN to act on an item
(buy, reorder, run out, how long stock lasts), and fill period_column and
value_column with its consumption series; a later step computes the dates.
Do not set needs_computation for it.

""" + COMPUTATION_RULE + """

CHARTS. `charts` is a list, filled ONLY when the user asked for a visual
(chart, graph, plot, visualise, draw); otherwise empty. One measure or scale
per chart, at most four, each with its own title. Line for change over time,
bar for magnitude across categories, pie only for a few parts of one whole.
`x` and `y` are columns your query returns. Empty when the result is a single
number, free text or one row.

Also list up to three `focus_points`: specific things the query is built to
surface (an outlier, a concentration, a gap, a risk), never generic remarks.

SCHEMA
{schema}"""


def build_limit_rule(row_limit: int) -> str:


    return ("Add no LIMIT of your own: the app shows every matching row. Add one only "
            "for a top N the user asked for, with exactly that number.")


def build_period_block(period: Optional[dict]) -> str:

    window = Window.from_dict(period)
    if window is None or not window.is_bounded:
        return ""
    start, end_exclusive = window.sql_bounds()
    return f"""
Period (resolved by the system; final): {window.label()}, inclusive.
Filter the relevant date column as
    <date column> >= DATE '{start}' AND <date column> < DATE '{end_exclusive}'
and use no CURRENT_DATE, NOW(), CURRENT_TIMESTAMP or INTERVAL in the query.
"""


def build_follow_up_period(previous: Optional[dict], current: Optional[dict]) -> str:


    old, new = Window.from_dict(previous), Window.from_dict(current)
    if old is None or not old.is_bounded:
        if new is not None and new.is_bounded:
            start, end_exclusive = new.sql_bounds()
            return f"""
That query was not limited to a resolved period. This question covers
{new.label()}, inclusive: limit the date column to
    <date column> >= DATE '{start}' AND <date column> < DATE '{end_exclusive}'
"""
        return ""
    if new is None or not new.is_bounded:
        return f"""
That query covered {old.label()}. No period was resolved for this question:
keep those dates unless the question asks for every date.
"""
    if (old.start, old.end) == (new.start, new.end):
        return ""
    start, end_exclusive = new.sql_bounds()
    return f"""
That query covered {old.label()}. This question covers {new.label()}, inclusive.
Replace every date limit taken from that query with
    <date column> >= DATE '{start}' AND <date column> < DATE '{end_exclusive}'
and keep none of its old dates.
"""


_DIMENSION_WORDS = {
    "movement_type": "movement type",
    "requisition_type": "requisition type",
    "order_type": "order type",
    "month": "month (of the date that query filters or reports on)",
}


def build_breakdown(breakdown_by: str) -> str:

    if breakdown_by and breakdown_by != "other":
        by = _DIMENSION_WORDS.get(breakdown_by, breakdown_by)
    else:
        by = "what the new question names"
    return f"""
This question is a BREAKDOWN of that query by {by}. Keep the same population:
its FROM, JOIN and WHERE, every filter and every date limit, exactly as they
are. Group that population by {by}: one row per {by}, each with the figure that
query counted or summed. Do not list its individual rows, and do not add or drop
a filter.
"""


def build_sql_prompt(
    question: str,
    intent: str,
    entities: dict,
    context: list[str],
    previous_sql: str = "",
    error: str = "",
    period: Optional[dict] = None,
    previous_period: Optional[dict] = None,
    breakdown_by: Optional[str] = None,
) -> str:


    context_block = "\n\n".join(context) if context else "(none)"

    prompt = f"""Business question:
{question}

Intent: {intent or "not stated"}
Entities: {entities or "none extracted"}
{build_period_block(period)}
Business context (term meanings and their column mappings):
{context_block}
"""

    if error:
        prompt += f"""
Your previous query FAILED. Fix it.

Previous SQL:
{previous_sql}

PostgreSQL error:
{error}

Work out what the error means (a missing column, a bad join, a type mismatch),
then write a corrected query. Do not repeat the same mistake.
"""
    elif previous_sql and breakdown_by:
        prompt += f"""
Previous SQL (the query that answered the LAST question in this conversation):
{previous_sql}
{build_follow_up_period(previous_period, period)}{build_breakdown(breakdown_by)}"""
    elif previous_sql:


        prompt += f"""
Previous SQL (the query that answered the LAST question in this conversation):
{previous_sql}
{build_follow_up_period(previous_period, period)}
If the new question follows up on that one (listing what it counted, naming
what it summarised, breaking it down, narrowing it), START FROM THIS QUERY:
keep its FROM, JOIN and WHERE and change only what the new question asks, so
a list has exactly as many rows as the count the user was given. If the new
question is unrelated, ignore it and write a fresh query.
"""

    prompt += "\nWrite the query."
    return prompt
