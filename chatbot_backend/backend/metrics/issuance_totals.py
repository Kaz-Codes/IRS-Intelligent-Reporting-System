from backend.metrics.base import (
    ISSUANCE_STATUSES,
    Metric, branch_alias_filter, contains_filter, item_filter, period_filter, money, count,
)


METRIC = Metric(
    name="issuance_totals",
    definition=(
        "Issuance totals: issue lines, issuance documents (distinct issuance codes), "
        "items and value in PKR issued from the store, for every status unless a "
        "status is given, filtered by branch, department, items and issue date."
    ),
    grain="one row: the totals",
    unit="issuance totals",
    permissions=("can_view_inventory_dashboard",),
    kind="aggregate",
    source="sql",
    definition_ref="consumption-and-issued",
    columns={"issue_lines": count(), "issuance_documents": count(), "items": count(), "value": money("PKR")},
    use_when=("How many issuance lines, issuance documents or items were issued, or "
              "the value issued, in a period, at a branch, to a department or of named "
              "items."),
    not_when=("The quantity consumed or issued, month by month or in total, is "
              "monthly_consumption (these totals carry no quantity); the most consumed items "
              "ranked is consumption_ranking; issued figures for one item's stock "
              "position are item_stock_position; a list of individual issue lines or a "
              "breakdown by department or item is ad_hoc."),
    statuses=ISSUANCE_STATUSES,
    period_label="issue date",
    filters={
        "status": "i.status = :status",
        "branch": branch_alias_filter("i.branch"),
        "department": contains_filter("i.department", "department"),
        "items": item_filter("i.item_code"),
        "period": period_filter("i.from_date"),
    },
    notes=("A line is one issuance row; a document is one issuance code, which "
           "issues many lines.",
           "Every issuance status is counted unless the question names one; that "
           "is also what consumption counts (business decision 2026-12-03)."),
    sql="""
SELECT COUNT(*) AS issue_lines,
       COUNT(DISTINCT i.issuance_code) AS issuance_documents,
       COUNT(DISTINCT i.item_code) AS items,
       SUM(i.total_price) AS value,
       MIN(i.from_date) AS first_issue_date,
       MAX(i.from_date) AS last_issue_date
FROM issuance AS i
WHERE TRUE{filters}
""".strip(),
)
