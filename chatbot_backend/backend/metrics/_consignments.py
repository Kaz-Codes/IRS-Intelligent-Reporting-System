from backend.metrics.base import (
    IMPORT_SCHEME_FILTERS, branch_alias_filter, contains_filter, period_filter,
)

COLUMNS = """
SELECT c.id AS consignment_id,
       g.payment_instrument,
       g.instrument_number,
       s.name AS supplier,
       g.origin,
       br.name AS works,
       c.current_status,
       c.mode_of_shipment,
       c.etd,
       c.eta,
       c.eta_works,
       g.currency,
       c.foreign_total,
       g.exchange_rate,
       c.pkr_total AS pkr_value_approx
FROM consignments AS c
JOIN consignment_batch_groups AS g ON g.id = c.batch_group_id
LEFT JOIN suppliers AS s ON s.id = g.supplier_id
LEFT JOIN branches AS br ON br.id = g.works_branch_id""".strip()

FILTERS = {
    "supplier": contains_filter("s.name", "supplier"),
    "branch": branch_alias_filter("br.name"),
    "period": period_filter("c.eta_works"),
    **IMPORT_SCHEME_FILTERS,
}

PERIOD_LABEL = "consignment ETA at works"
