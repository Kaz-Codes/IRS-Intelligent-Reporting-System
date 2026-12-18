CAN_VIEW_IMPORTS = "can_view_imports_consignments"
CAN_ADD_IMPORTS = "can_add_imports_consignments"
CAN_EDIT_IMPORTS = "can_edit_imports_consignments"


CAN_VIEW_LOGISTICS = "can_view_logistics_consignments"
CAN_ADD_LOGISTICS = "can_add_logistics_consignments"
CAN_EDIT_LOGISTICS = "can_edit_logistics_consignments"


CAN_VIEW_TRUCKING = "can_view_trucking_consignments"
CAN_ADD_TRUCKING = "can_add_trucking_consignments"
CAN_EDIT_TRUCKING = "can_edit_trucking_consignments"


CAN_VIEW_OVERVIEW_DASHBOARD = "can_view_overview_dashboard"
CAN_VIEW_IMPORTS_DASHBOARD = "can_view_imports_dashboard"
CAN_VIEW_LOGISTICS_DASHBOARD = "can_view_logistics_dashboard"
CAN_VIEW_PURCHASES_DASHBOARD = "can_view_purchases_dashboard"
CAN_VIEW_INVENTORY_DASHBOARD = "can_view_inventory_dashboard"


CAN_VIEW_MASTER = "can_view_master"
CAN_ADD_MASTER = "can_add_master"
CAN_EDIT_MASTER = "can_edit_master"


CAN_USE_ASSISTANT = "can_use_assistant"
CAN_MAKE_REPORTS = "can_make_reports"


ALL_PERMISSIONS = [
    CAN_VIEW_IMPORTS, CAN_ADD_IMPORTS, CAN_EDIT_IMPORTS,
    CAN_VIEW_LOGISTICS, CAN_ADD_LOGISTICS, CAN_EDIT_LOGISTICS,
    CAN_VIEW_TRUCKING, CAN_ADD_TRUCKING, CAN_EDIT_TRUCKING,
    CAN_VIEW_OVERVIEW_DASHBOARD, CAN_VIEW_IMPORTS_DASHBOARD, CAN_VIEW_LOGISTICS_DASHBOARD,
    CAN_VIEW_PURCHASES_DASHBOARD, CAN_VIEW_INVENTORY_DASHBOARD,
    CAN_VIEW_MASTER, CAN_ADD_MASTER, CAN_EDIT_MASTER,
    CAN_USE_ASSISTANT, CAN_MAKE_REPORTS,
]

ALL_PERMISSIONS_SET = frozenset(ALL_PERMISSIONS)
