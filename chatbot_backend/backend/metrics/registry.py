import re
from typing import Dict, Tuple

from backend.metrics import (
    consumption_ranking, containers, dead_stock, export_orders, import_consignments, imports_in_transit,
    inventory_value, issuance_totals, item_categories, item_master, item_stock_position,
    item_types, items_in_stock, local_purchases, monthly_consumption, out_of_stock_by_branch,
    pending_requisitions, shaft_catalogue_items, shaft_catalogue_types,
    shaft_import_lines, shaft_import_types, shaft_stock_total, shafts_in_transit,
    supplier_spend, trucking_trips, trucking_vehicles,
)
from backend.metrics.base import AD_HOC, BREAKDOWN_DIMENSIONS, COLUMN_KINDS, SOURCES, Metric

_MODULES = (
    item_master, item_types, item_categories,
    shaft_catalogue_types, shaft_catalogue_items, shaft_import_types, shaft_import_lines,
    shafts_in_transit, shaft_stock_total,
    item_stock_position, items_in_stock, out_of_stock_by_branch,
    dead_stock, inventory_value,
    monthly_consumption, consumption_ranking, issuance_totals, pending_requisitions,
    export_orders, containers,
    trucking_trips, trucking_vehicles,
    import_consignments, imports_in_transit,
    supplier_spend, local_purchases,
)

CATALOGUE: Dict[str, Metric] = {m.METRIC.name: m.METRIC for m in _MODULES}
assert len(CATALOGUE) == len(_MODULES), "two metrics share a name"
assert AD_HOC not in CATALOGUE
_COLUMN = re.compile(r"^[a-z_][a-z0-9_]*$")
for _metric in CATALOGUE.values():
    assert _metric.source in SOURCES, (_metric.name, _metric.source)
    assert _metric.definition_ref, _metric.name
    for _column, _declared in _metric.columns.items():
        assert _COLUMN.match(_column) and _declared.kind in COLUMN_KINDS, (_metric.name, _column)
    for _dimension, _sibling in _metric.breakdowns.items():
        assert _dimension in BREAKDOWN_DIMENSIONS and _dimension != "other", _dimension
        assert _sibling in CATALOGUE and _sibling != _metric.name, _sibling
        
        assert _dimension in CATALOGUE[_sibling].dimensions, (_metric.name, _sibling)
    for _dimension, _column in _metric.dimensions.items():
        assert _dimension in BREAKDOWN_DIMENSIONS and _dimension != "other", _dimension
        assert _COLUMN.match(_column), _column
    for _column in _metric.breakdown_sums:
        assert _COLUMN.match(_column) and _column != "rows", _column
        assert _column not in _metric.dimensions.values(), _column


def names() -> Tuple[str, ...]:
    return tuple(CATALOGUE)


def breakdown_sibling(name, dimension) -> str:

    if not is_metric(name) or not dimension:
        return ""
    return CATALOGUE[name].breakdowns.get(dimension, "")


def groups_by(name, dimension) -> bool:


    return is_metric(name) and bool(dimension) and dimension in CATALOGUE[name].dimensions


def get(name: str) -> Metric:

    return CATALOGUE[name]


def is_metric(name) -> bool:
    return isinstance(name, str) and name in CATALOGUE


def catalogue_text() -> str:

    lines = [f"{name}: {metric.describe()}" for name, metric in CATALOGUE.items()]
    lines.append(
        f"{AD_HOC}: none of the above answers the question as asked; a query is "
        "written for it. Choose it rather than the nearest metric."
    )
    return "\n".join(lines)
