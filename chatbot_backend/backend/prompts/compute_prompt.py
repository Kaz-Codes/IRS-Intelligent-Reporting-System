from backend.tools.stats import is_null, is_number

PROMPT_VERSION = "2026-12-04.1"

COMPUTE_SYSTEM_PROMPT = """You choose ONE statistics function to run over a query result.
You do not compute anything and you do not write code; the function runs in code.

FUNCTIONS (value columns must be numeric)
- correlation: Pearson correlation of exactly 2 columns. No options.
- coefficient_of_variation: sample sd / mean, in %, of 1 column. No options.
- percentiles: of 1 column. options.percentiles: list of numbers in `0..100` (required).
- z_scores: per row, of 1 column. Optional options.order_by, options.label_column.
- hhi: concentration of 1 column (Herfindahl-Hirschman, `0..10000`). No options.
- gini: inequality of 1 column (0-1). No options.
- growth_period_over_period: % change row to row, of 1 column.
  Optional options.order_by, options.label_column.
- growth_compound: compound % growth per period from first to last value of
  1 column. Optional options.order_by, options.periods (whole number >= 1).
- moving_average: per row, of 1 column. options.window (whole number >= 1,
  required). Optional options.order_by, options.label_column.

OUTPUT
- function: one name above, or null when none of them answers the task.
- columns: the value column(s), taken from the list you are given.
- group_by: columns to run the function separately for each group of, or [].
- options: only the options listed for that function; leave the rest null.
  order_by is the column that puts rows in time order; label_column names
  each row in a per-row result. Both must be columns from the list.

Use only the columns you are given. If the task needs anything else, return
function null."""


def build_compute_prompt(task: str, question: str, columns: list, rows: list) -> str:

    described = "\n".join(f"- {name} ({_kind(name, rows)})" for name in columns)
    return f"""User question:
{question}

What to compute:
{task}

Columns in the result:
{described}

Choose the function."""


def _kind(column: str, rows: list) -> str:

    present = [row.get(column) for row in rows if not is_null(row.get(column))]
    if present and all(is_number(v) for v in present):
        return "numeric"
    return "not numeric"
