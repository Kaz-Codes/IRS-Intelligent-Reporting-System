from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Tuple

from backend.context.user import UserContext

IMPORTS = "can_view_imports_consignments"
LOGISTICS = "can_view_logistics_consignments"
TRUCKING = "can_view_trucking_consignments"
PURCHASES = "can_view_purchases_dashboard"
INVENTORY = "can_view_inventory_dashboard"
MASTER = "can_view_master"


MODULE_LABELS: Dict[str, str] = {
    IMPORTS: "imports",
    LOGISTICS: "logistics",
    TRUCKING: "trucking",
    PURCHASES: "purchases",
    INVENTORY: "inventory",
    MASTER: "item master",
}


KNOWN_PERMISSIONS = frozenset({
    IMPORTS, "can_add_imports_consignments", "can_edit_imports_consignments",
    LOGISTICS, "can_add_logistics_consignments", "can_edit_logistics_consignments",
    TRUCKING, "can_add_trucking_consignments", "can_edit_trucking_consignments",
    "can_view_overview_dashboard", "can_view_imports_dashboard",
    "can_view_logistics_dashboard", PURCHASES, INVENTORY,
    MASTER, "can_add_master", "can_edit_master",
    "can_use_assistant", "can_make_reports",
})

REFERENCE: Tuple[str, ...] = ()

RELATION_PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    
    "consignments": (IMPORTS,),
    "consignment_items": (IMPORTS,),
    "consignment_batch_groups": (IMPORTS,),
    "consignment_order_items": (IMPORTS,),
    "payments": (IMPORTS,),
    "eta_revision_history": (IMPORTS,),
    "status_update_history": (IMPORTS,),
    "v_import_shafts": (IMPORTS,),
    
    "logistics_consignments": (LOGISTICS,),
    "logistics_items": (LOGISTICS,),
    "logistics_packages": (LOGISTICS,),
    "logistics_containers": (LOGISTICS,),
    "logistics_order_groups": (LOGISTICS,),
    "logistics_jobs": (LOGISTICS,),
    "logistics_job_items": (LOGISTICS,),
    "logistics_status_history": (LOGISTICS,),
    
    "trucking_consignments": (TRUCKING,),
    "trucking_vehicles": (TRUCKING,),
    
    "purchases_data": (PURCHASES,),
    
    "stock": (INVENTORY,),
    "issuance": (INVENTORY,),
    "store_requisition": (INVENTORY,),
    "v_item_stock_position": (INVENTORY,),
    "v_out_of_stock_by_branch": (INVENTORY,),
    "v_item_consumption_monthly": (INVENTORY,),
    "v_dead_stock": (INVENTORY, PURCHASES),
    "v_item_demand_picture": (INVENTORY, IMPORTS),
    
    "items": REFERENCE,
    "hs_codes": REFERENCE,
    "suppliers": REFERENCE,
    "branches": REFERENCE,
    "ports": REFERENCE,
    "clearing_agents": REFERENCE,
    "customers": REFERENCE,
    "v_branches": REFERENCE,
    "v_branch_aliases": REFERENCE,
    "v_item_types": REFERENCE,
    "v_import_shaft_material": REFERENCE,
}

NOT_AVAILABLE = "That data is not available to the assistant, so I could not answer that part."


def _label_list(names: List[str]) -> str:
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def decline_message(missing: Iterable[str]) -> str:

    order = list(MODULE_LABELS)
    labels = [MODULE_LABELS[p] for p in sorted(set(missing), key=order.index)]
    return (f"You do not have access to {_label_list(labels)} data in the ERP, "
            f"so I could not answer that part.")


def _held(user: Optional[UserContext]) -> FrozenSet[str]:
    return user.permissions if user is not None else frozenset()


def required(relations: Iterable[str]) -> Optional[FrozenSet[str]]:


    names = [r.lower() for r in relations]
    if any(r not in RELATION_PERMISSIONS for r in names):
        return None
    needed = {p for r in names for p in RELATION_PERMISSIONS[r]}
    if names and not needed:
        needed = {MASTER}
    return frozenset(needed)


def refusal(user: Optional[UserContext], relations: Iterable[str]) -> Optional[str]:


    needed = required(relations)
    if needed is None:
        return NOT_AVAILABLE
    if user is None:
        return decline_message(needed) if needed else NOT_AVAILABLE
    if user.is_admin:
        return None
    missing = needed - _held(user)
    return decline_message(missing) if missing else None


def metric_refusal(user: Optional[UserContext], metric_name: str) -> Optional[str]:

    from backend.metrics import registry

    needed = frozenset(registry.get(metric_name).permissions)
    if user is None:
        return decline_message(needed)
    if user.is_admin:
        return None
    missing = needed - _held(user)
    return decline_message(missing) if missing else None


def holds(user: Optional[UserContext], *needed: str) -> bool:

    if user is None:
        return False
    return user.is_admin or set(needed) <= user.permissions


def modules_of(permissions: Iterable[str]) -> Tuple[str, ...]:

    held = set(permissions)
    return tuple(label for p, label in MODULE_LABELS.items() if p in held)


def to_state(user: Optional[UserContext]) -> Optional[Dict[str, Any]]:

    if user is None:
        return None
    return {"user_id": user.user_id, "display_name": user.display_name,
            "is_admin": bool(user.is_admin), "permissions": sorted(user.permissions)}


def from_state(state: Mapping[str, Any]) -> Optional[UserContext]:

    entry = state.get("user") if state else None
    if not isinstance(entry, Mapping):
        return None
    held = frozenset(p for p in entry.get("permissions") or () if p in KNOWN_PERMISSIONS)
    is_admin = bool(entry.get("is_admin"))
    return UserContext(user_id=entry.get("user_id"), display_name=entry.get("display_name"),
                       role="admin" if is_admin else None, modules=modules_of(held),
                       is_admin=is_admin, permissions=held)
