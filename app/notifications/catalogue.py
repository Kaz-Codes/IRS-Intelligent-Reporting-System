from app.accounts.permissions import (
    CAN_VIEW_IMPORTS, CAN_VIEW_INVENTORY_DASHBOARD, CAN_VIEW_LOGISTICS,
    CAN_VIEW_TRUCKING,
)
from app.enums import (
    NotificationModule as M,
    NotificationSeverity as S,
    NotificationTier as T,
)


EVENT_CATALOGUE = {


    "imports.eta_slipped_major": {
        "severity": S.CRITICAL.value,
        "tier": T.EXECUTIVE.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,


        "title_template": "ETA slipped {slip_days}d — {consignment_no}",
        "body_template": (
            "{consignment_no} from {supplier} has moved its ETA from "
            "{old_eta} to {new_eta} — {slip_days} days later."
        ),
    },

    "imports.demurrage_risk": {
        "severity": S.CRITICAL.value,
        "tier": T.EXECUTIVE.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "Demurrage risk — {reference}",
        "body_template": (
            "{reference} has {free_days_left} free day(s) left at {port}. "
            "Landed {arrived_on}; demurrage begins {demurrage_starts} if it "
            "is not cleared."
        ),
        "grouped_title_template": "{count} consignments at demurrage risk",
        "grouped_body_template": (
            "{count} consignments are within their last free days at port. Raised as one summary because too many crossed at once — open the Imports list to see them."
        ),
    },

    "imports.clearance_aging": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "In clearance {days_in_clearance}d — {reference}",
        "body_template": (
            "{reference} has sat at \"{status}\" for {days_in_clearance} days "
            "at {port}, handled by {clearing_agent}."
        ),
        "grouped_title_template": "{count} consignments aging in clearance",
        "grouped_body_template": (
            "{count} consignments have been in customs clearance longer than the alert threshold. Raised as one summary because too many crossed at once — open the Imports list, filtered to the Clearance stage."
        ),
    },

    "imports.payment_overdue": {
        "severity": S.IMPORTANT.value,
        "tier": T.EXECUTIVE.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "Payment {days_overdue}d overdue — {reference}",
        "body_template": (
            "{instrument} {instrument_number} against {reference} "
            "({supplier}) was due {due_date} and is {days_overdue} days "
            "overdue."
        ),
        "grouped_title_template": "{count} payments overdue",
        "grouped_body_template": (
            "{count} payments are past their retirement date and still unpaid. Raised as one summary because too many crossed at once."
        ),
    },


    "logistics.packing_late": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "Late due to packing {packing_delay}d — {mo}",
        "body_template": (
            "{mo} for {customer} is not packed yet, {packing_delay} days after "
            "its First RFD ({first_rfd}). Packing is causing the delay — "
            "{packing_delay} days so far."
        ),
        "grouped_title_template": "{count} orders late due to packing",
        "grouped_body_template": (
            "{count} orders are past their First RFD and still not packed. Raised as one summary because too many crossed at once — open the Logistics list."
        ),
    },


    "logistics.marketing_late": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "Late due to marketing {marketing_delay}d — {mo}",
        "body_template": (
            "{mo} for {customer} was packed on {packing_date} and has not left "
            "the factory. Marketing is causing the delay — {marketing_delay} "
            "days. Packing delay was {packing_delay} days; {total_delay} days "
            "since its First RFD ({first_rfd})."
        ),
        "grouped_title_template": "{count} orders late due to marketing",
        "grouped_body_template": (
            "{count} packed orders have been waiting to leave the factory longer than the allowance. Raised as one summary because too many crossed at once — open the Logistics list."
        ),
    },

    
    "logistics.gate_out_delay": {
        "severity": S.INFO.value,
        "tier": T.MANAGERIAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "Left the factory {total_delay}d late — {mo}",
        "body_template": (
            "{mo} for {customer} gated out on {gate_out_date}, {total_delay} "
            "days after its First RFD ({first_rfd}): packing delay "
            "{packing_delay} days, marketing delay {marketing_delay} days."
        ),
        "grouped_title_template": "{count} orders left the factory late",
        "grouped_body_template": (
            "{count} orders gated out after their First RFD. Raised as one summary because too many crossed at once."
        ),
    },

    "logistics.detention_risk": {
        "severity": S.CRITICAL.value,
        "tier": T.EXECUTIVE.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "Detention risk — container {container_no}",
        "body_template": (
            "Container {container_no} on order {mo_no} for {customer} has "
            "been held {days_held} days. Detention charges begin "
            "{detention_starts}."
        ),
        "grouped_title_template": "{count} containers at detention risk",
        "grouped_body_template": (
            "{count} containers are approaching their detention window. Raised as one summary because too many crossed at once."
        ),
    },


    "trucking.request_aged": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.TRUCKING.value,
        "permission": CAN_VIEW_TRUCKING,
        "admin_only": False,
        "title_template": "Trucking request open {days_open}d — {source_ref}",
        "body_template": (
            "{label} was handed to Trucking {days_open} days ago and no job "
            "has taken it."
        ),
        "grouped_title_template": "{count} trucking requests unclaimed",
        "grouped_body_template": (
            "{count} handed-over requests have gone unclaimed past the alert threshold. Raised as one summary because too many crossed at once."
        ),
    },


    "inventory.below_reorder": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.INVENTORY.value,
        "permission": CAN_VIEW_INVENTORY_DASHBOARD,
        "admin_only": False,
        "title_template": "Below reorder — {item_name} ({specification}) at {branch}",
        "body_template": (
            "{item_name} ({specification}) at {branch} — {available_qty} "
            "available, reorder at {reorder_level}. Rank {rank} at this "
            "branch."
        ),
        "grouped_title_template": "{count} critical items below reorder level",
        "grouped_body_template": (
            "{count} rank A/B items are at or below their reorder level. Raised as one summary because too many crossed at once — open the Stores dashboard for the itemised list, where each carries its specification."
        ),
    },

    "inventory.stockout": {
        "severity": S.CRITICAL.value,
        "tier": T.EXECUTIVE.value,
        "module": M.INVENTORY.value,
        "permission": CAN_VIEW_INVENTORY_DASHBOARD,
        "admin_only": False,
        "title_template": "Stockout — {item_name} ({specification}) at {branch}",
        "body_template": (
            "{item_name} ({specification}) is out of stock at {branch} — "
            "nothing available against a reorder level of {reorder_level}. "
            "Rank {rank} at this branch."
        ),
        "grouped_title_template": "{count} critical items out of stock",
        "grouped_body_template": (
            "{count} rank A/B items that are actually moving have run to zero available. Raised as one summary because too many crossed at once — open the Stores dashboard for the itemised list, where each carries its specification."
        ),
    },


    "imports.created": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "New consignment {reference}",
        "body_template": "{reference} from {party} has been created.",
    },

    "imports.status_changed": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "{reference} — {new_status}",
        "body_template": "{reference} moved from {old_status} to {new_status}.",
    },

    "imports.completed": {
        "severity": S.INFO.value,
        "tier": T.MANAGERIAL.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "{reference} completed",
        "body_template": "{reference} from {party} has reached {status}.",
    },

    "imports.deleted": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.IMPORTS.value,
        "permission": CAN_VIEW_IMPORTS,
        "admin_only": False,
        "title_template": "Consignment {reference} deleted",
        "body_template": (
            "{reference} from {party}, valued {value}, was deleted by "
            "{deleted_by}. It is hidden from the list but not destroyed — an "
            "admin can restore it."
        ),
    },


    "logistics.created": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "New order {reference}",
        "body_template": "{reference} for {party} has been created.",
    },

    "logistics.status_changed": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "{reference} — {new_status}",
        "body_template": "{reference} moved from {old_status} to {new_status}.",
    },

    "logistics.completed": {
        "severity": S.INFO.value,
        "tier": T.MANAGERIAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "{reference} delivered",
        "body_template": "{reference} for {party} has reached {status}.",
    },

    "logistics.deleted": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.LOGISTICS.value,
        "permission": CAN_VIEW_LOGISTICS,
        "admin_only": False,
        "title_template": "Order {reference} deleted",
        "body_template": (
            "{reference} for {party}, valued {value}, was deleted by "
            "{deleted_by}. It is hidden from the list but not destroyed — an "
            "admin can restore it."
        ),
    },


    "trucking.created": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.TRUCKING.value,
        "permission": CAN_VIEW_TRUCKING,
        "admin_only": False,
        "title_template": "New trucking job {reference}",
        "body_template": "{reference} with {party} has been created.",
    },

    "trucking.status_changed": {
        "severity": S.INFO.value,
        "tier": T.OPERATIONAL.value,
        "module": M.TRUCKING.value,
        "permission": CAN_VIEW_TRUCKING,
        "admin_only": False,
        "title_template": "{reference} — {new_status}",
        "body_template": (
            "{reference}: its vehicles have moved from {old_status} to "
            "{new_status}."
        ),
    },

    "trucking.completed": {
        "severity": S.INFO.value,
        "tier": T.MANAGERIAL.value,
        "module": M.TRUCKING.value,
        "permission": CAN_VIEW_TRUCKING,
        "admin_only": False,
        "title_template": "{reference} delivered",
        "body_template": "{reference} with {party}: every vehicle has {status}.",
    },

    "trucking.deleted": {
        "severity": S.IMPORTANT.value,
        "tier": T.MANAGERIAL.value,
        "module": M.TRUCKING.value,
        "permission": CAN_VIEW_TRUCKING,
        "admin_only": False,
        "title_template": "Trucking job {reference} deleted",
        "body_template": (
            "{reference} with {party}, valued {value}, was deleted by "
            "{deleted_by}. It is hidden from the list but not destroyed — an "
            "admin can restore it."
        ),
    },


    "system.backup_failed": {
        "severity": S.CRITICAL.value,
        "tier": T.MANAGERIAL.value,
        "module": M.SYSTEM.value,
        
        
        "permission": None,
        "admin_only": True,
        "title_template": "Backup failed",
        "body_template": (
            "The {backup_kind} backup failed at {failed_at}: {error}"
        ),
    },
}


def get_event(event_type):

    return EVENT_CATALOGUE.get(event_type)
