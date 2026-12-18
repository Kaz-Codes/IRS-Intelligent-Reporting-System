BUSINESS_TABLES = (
    "items", "suppliers", "branches", "ports", "clearing_agents", "customers",
    "stock", "issuance", "store_requisition", "purchases_data",
    "consignments", "consignment_items", "payments",
    "logistics_consignments", "logistics_items", "logistics_packages",
    "logistics_containers",
    "trucking_consignments", "trucking_vehicles",
)


ORDER_TABLES = ("consignment_batch_groups", "consignment_order_items")


EXPORT_ORDER_TABLES = ("logistics_order_groups", "logistics_jobs", "logistics_job_items")


HISTORY_TABLES = (
    "eta_revision_history", "status_update_history",
    "logistics_status_history", "hs_codes",
)


SEMANTIC_VIEWS = (
    "v_branches", "v_branch_aliases",
    "v_item_stock_position", "v_out_of_stock_by_branch",
    "v_dead_stock", "v_item_types",
    "v_item_consumption_monthly", "v_item_demand_picture",
    "v_import_shafts", "v_import_shaft_material",
)


RETIRED_VIEWS = ("v_out_of_stock_items", "v_branch_depleted_items")


ROLES_REVISION_RELATIONS = frozenset(BUSINESS_TABLES + ORDER_TABLES + HISTORY_TABLES
                                     + SEMANTIC_VIEWS + RETIRED_VIEWS)

ALLOWED_RELATIONS = ((ROLES_REVISION_RELATIONS - frozenset(RETIRED_VIEWS))
                     | frozenset(EXPORT_ORDER_TABLES))
