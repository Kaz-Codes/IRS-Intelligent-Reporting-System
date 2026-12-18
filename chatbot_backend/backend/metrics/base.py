from dataclasses import dataclass, field
from typing import Callable, Dict, FrozenSet, Literal, Tuple, Union

AD_HOC = "ad_hoc"

SOURCES = ("sql", "erp_kpi")
COLUMN_KINDS = ("quantity", "money", "price", "count", "measure")


@dataclass(frozen=True)
class Column:


    kind: str
    unit: str = ""
    unit_column: str = ""

    def as_dict(self) -> Dict[str, str]:
        return {"kind": self.kind, "unit": self.unit, "unit_column": self.unit_column}


def quantity(unit_column: str = "uom", unit: str = "") -> Column:
    return Column("quantity", unit=unit, unit_column="" if unit else unit_column)


def money(currency: str = "PKR", currency_column: str = "") -> Column:
    return Column("money", unit="" if currency_column else currency, unit_column=currency_column)


def price(currency: str = "PKR", currency_column: str = "") -> Column:
    return Column("price", unit="" if currency_column else currency, unit_column=currency_column)


def count() -> Column:
    return Column("count")


def measure(unit: str = "") -> Column:
    return Column("measure", unit=unit)


PARAMETERS = ("items", "item_name", "branch", "supplier", "customer", "category",
              "department", "status", "order_type", "movement_type", "requisition_type",
              "consignment_type", "mode_of_shipment", "period", "top_n")


NARROWING_FIELDS = ("items", "branch", "supplier", "customer", "category", "department",
                    "status", "order_type", "movement_type", "requisition_type",
                    "consignment_type", "mode_of_shipment", "period")


BREAKDOWN_DIMENSIONS = ("branch", "department", "category", "month", "supplier",
                        "customer", "status", "movement_type", "item",
                        "requisition_type", "order_type", "other")


@dataclass(frozen=True, kw_only=True)
class Metric:
    name: str
    definition: str           
    grain: str                
    unit: str                 
    
    
    permissions: Tuple[str, ...]
    kind: Literal["list", "aggregate"]
    sql: Union[str, Callable[[FrozenSet[str]], str]]
    use_when: str = ""                
    not_when: str = ""                
    
    filters: Dict[str, str] = field(default_factory=dict)
    statuses: Tuple[str, ...] = ()    
    
    
    departments: Tuple[str, ...] = ()
    period_label: str = ""            
    month_floor: bool = False         
    ranks: bool = False               
    default_top_n: int = 0            
    bases: Tuple[str, ...] = ()       
    item_subject: bool = False        
    totals: Tuple[str, ...] = ()      
    notes: Tuple[str, ...] = ()       
    
    filter_notes: Dict[str, str] = field(default_factory=dict)
    
    absent_notes: Dict[str, str] = field(default_factory=dict)
    
    
    excluded_branches: Tuple[str, ...] = ()
    
    implies: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    
    breakdowns: Dict[str, str] = field(default_factory=dict)
    
    dimensions: Dict[str, str] = field(default_factory=dict)
    
    breakdown_sums: Tuple[str, ...] = ()
    source: Literal["sql", "erp_kpi"]     
    definition_ref: str                  
    columns: Dict[str, Column]           
    review_note: str = ""             

    def template(self, present: FrozenSet[str]) -> str:
        return self.sql(present) if callable(self.sql) else self.sql

    @property
    def takes_items(self) -> bool:
        return "items" in self.filters

    def describe(self) -> str:

        takes = [p for p in PARAMETERS if p in self.filters]
        if self.ranks:
            takes.append("top_n")
        line = f"{self.definition} Grain: {self.grain}."
        line += f" Use when: {self.use_when} Do not use when: {self.not_when}"
        if takes:
            line += f" Takes: {', '.join(dict.fromkeys(takes))}."
        if self.statuses:
            line += " Status values: " + "; ".join(self.statuses) + "."
        if self.departments:
            line += " Department values: " + "; ".join(self.departments) + "."
        return line


IMPORT_STATUSES = (
    "Pending to be order", "TT/LC in Process", "Under Production", "Under Inspection",
    "Ready Awaiting Sailing", "In Transit", "Arrived at Port", "Under Custom Clearance",
    "Under Examination", "Under Assessment", "Under De-Stuffing", "Assigned to Gate Out",
    "Arrived at HUB", "On Road", "Arrived at Works", "Order Cancelled",
)
EXPORT_STATUSES = (
    "Under Production", "Under Packing", "Dispatched", "Transportation",
    "Under Shipping Arrangement", "At HUB", "At Port", "On Water", "Delivered",
)


ISSUANCE_STATUSES = ("Issue", "Hold", "HoldIssuence")


DEPARTMENTS = ("Cement", "Sugar", "General")


VEHICLE_STATUSES = ("Going to load", "Loading", "On road", "Delivered")


SHAFT_CATEGORY = ("Shaft", "Shafts", "Forged bar", "Forged bars")


LOGISTICS_REVIEW = ("logistics module in progress (Muhtasham); re-check when "
                    "finished")


def branch_alias_filter(column: str) -> str:

    return f"{column} IN (SELECT a.alias FROM v_branch_aliases a WHERE a.branch_code = :branch)"


ITEM_CODES = "{col} = ANY(CAST(:item_codes AS TEXT[]))"
PERIOD = "{col} >= :period_start AND {col} < :period_end"
CONTAINS = "{col} ILIKE :{name} ESCAPE '\\'"


def item_filter(column: str) -> str:
    return ITEM_CODES.format(col=column)


def period_filter(column: str) -> str:
    return PERIOD.format(col=column)


def contains_filter(column: str, name: str) -> str:
    return CONTAINS.format(col=column, name=name)


IMPORT_SCHEME_FILTERS = {
    "consignment_type": "g.consignment_type = :consignment_type",
    "mode_of_shipment": "c.mode_of_shipment = ANY(CAST(:mode_of_shipment AS TEXT[]))",
}
