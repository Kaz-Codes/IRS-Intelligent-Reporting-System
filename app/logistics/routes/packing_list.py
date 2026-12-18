from app.logistics.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.helpers import (
    fetch_consignments_page, build_packing_list_groups, filter_packing_list_groups,
    select_packing_list_group,
)
from app.logistics import batching
from app.export_utils import xlsx_response
from typing import Optional
import logging

logger = logging.getLogger(__name__)


def _fetch_all_consignments(db):
    consignments, _ = fetch_consignments_page(
        db, include_deleted=False, status=None, order_type=None, customer=None,
        gate_out_from=None, gate_out_to=None, q=None,
        page=1, page_size=1_000_000, job_kind=None,
    )
    return consignments


def _build_all_groups(db):


    consignments = _fetch_all_consignments(db)
    group_ids = [c.order_group_id for c in consignments]
    batches_ever_by_group = batching.group_batch_counts(db, group_ids)
    return build_packing_list_groups(consignments, batches_ever_by_group)


@router.get("/packing-list")
def get_packing_list(request: Request, page: int = 1, page_size: int = 50, q: Optional[str] = None):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS, db)

        if page < 1:
            page = 1
        if page_size < 1 or page_size > 200:
            page_size = 50

        groups = filter_packing_list_groups(_build_all_groups(db), q)
        total = len(groups)
        start = (page - 1) * page_size
        page_groups = groups[start:start + page_size]

        return {
            "status_code": 200,
            "detail": "Packing list fetched",
            "data": page_groups,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size if total else 0,
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.packing_list")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()


PACKING_LIST_HEADERS = [
    "MO No.", "Packages in MO", "Total Gross Weight (kg)", "Colour Code",
    "Packing Works", "First RFD Date", "Actual RFD Date", "Target Packing Date",
    "Packing Date", "Packing Delay (days)",
    "Target Packing Material Mfg Date", "Actual Packing Material Mfg Date",
    "Packing Material Mfg Delay (days)",
    "Packing Status", "Quoted Cost", "Actual Cost", "Savings",
    "Order", "Package No.", "Box Weight (kg)",
    "Box Length (in)", "Box Width (in)", "Box Height (in)",
    "Net Weight (kg)", "Gross Weight (kg)",
    "Job No.", "Component", "Item Name", "Quantity",
]


def _packing_list_rows(groups):
    rows = []
    for g in groups:
        mo_label = g["mo_no"] or g["no_mo_label"]
        for p in g["packages"]:
            package_cells = [
                mo_label, g["total_packages"], g["total_weight_kg"], g["colour_code"],
                ", ".join(g["packing_works"]) or None, g["first_rfd_date"],
                g["actual_rfd_date"], g["target_packing_date"],
                g["packing_date"], g["packing_delay_days"],
                g["target_packing_material_mfg_date"], g["actual_packing_material_mfg_date"],
                g["packing_material_mfg_delay_days"], g["packing_status"],
                g["quoted_packing_cost"], g["actual_packing_cost"], g["savings"],
                p["order_label"], p["package_no"], p["box_weight"],
                p["box_length"], p["box_width"], p["box_height"],
                p["net_weight"], p["gross_weight"],
            ]


            if not p["items"]:
                rows.append(package_cells + [None, None, None, None])
            else:
                for it in p["items"]:
                    rows.append(package_cells + [it["job_no"], it["component_detail"], it["item_name"], it["quantity"]])
    return rows


@router.get("/packing-list/export")
def export_packing_list(request: Request, q: Optional[str] = None, group_key: Optional[str] = None):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS, db)

        all_groups = _build_all_groups(db)


        if group_key:
            groups = select_packing_list_group(all_groups, group_key)
        else:
            
            
            groups = filter_packing_list_groups(all_groups, q)

        rows = _packing_list_rows(groups)
        filename = "packing_list.xlsx"
        if group_key and groups:
            label = groups[0]["mo_no"] or groups[0]["no_mo_label"]
            filename = f"packing_list_{label}.xlsx"

        return xlsx_response(filename, PACKING_LIST_HEADERS, rows, sheet_title="Packing List")

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.packing_list")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
