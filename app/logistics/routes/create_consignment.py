from app.logistics.routes.router import router
from app.logistics import packing_progress
from app.notifications.lifecycle import notify_created
from app.logistics.helpers import order_reference
from app.logistics.schemas import LogisticsConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_LOGISTICS
from app.logistics.helpers import (
    create_consignment_object, create_order_group_object, create_child_objects,
    fetch_consignment, resolve_customer_id, recompute_job_derived,
    recompute_package_derived, recompute_package_numbers, recompute_hub_charges, find_or_create_container,
    sync_package_container_assignments,
)
from app.logistics import batching
from app.logistics.models import (
    LogisticsJob, LogisticsJobItem, LogisticsPackage,
)
from app.logistics.serializers import serialize_consignment
import logging

logger = logging.getLogger(__name__)

@router.post("/")
def create_consignment(
        consignment_data : LogisticsConsignmentSchema,
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_ADD_LOGISTICS, db)


        order_group = create_order_group_object(consignment_data, user)


        resolve_customer_id(order_group, db)

        order_group.jobs = create_child_objects(consignment_data.jobs, LogisticsJob)
        for job, job_data in zip(order_group.jobs, consignment_data.jobs or []):
            job.job_items = create_child_objects(job_data.items, LogisticsJobItem)
            recompute_job_derived(job)

        db.add(order_group)
        db.flush()   

        consignment = create_consignment_object(consignment_data, user, order_group.id)
        consignment.batch_no = 1
        consignment.packages = create_child_objects(consignment_data.packages, LogisticsPackage)

        db.add(consignment)
        db.flush()   

        consignment.order_group = order_group   


        for package in consignment.packages:
            recompute_package_derived(package, consignment)
        
        recompute_hub_charges(consignment)


        allocation_errors = batching.cross_batch_over_allocation_errors(db, consignment)
        if allocation_errors:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Cannot save: " + "; ".join(allocation_errors),
                    "errors": allocation_errors,
                },
            )

        recompute_package_numbers(consignment)


        resolved_containers = []
        for container_data in (consignment_data.containers or []):
            container = find_or_create_container(
                db, container_data.container_no, container_data.container_type, consignment.id
            )
            if container.consignment_id == consignment.id and container not in consignment.containers:
                consignment.containers.append(container)
            resolved_containers.append(container)

        container_id_to_package_ids = {
            container.id: schema.package_ids
            for container, schema in zip(resolved_containers, consignment_data.containers or [])
        }
        sync_package_container_assignments(consignment, container_id_to_package_ids)

        
        packing_progress.recompute(db, order_group.id)

        db.commit()
        db.refresh(consignment)


        notify_created(
            db, "logistics", consignment.id,
            reference=order_reference(consignment),
            party=order_group.customer_name or "unknown customer",
        )

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":201,
            "detail":"Order created",
            
            
            "data":serialize_consignment(consignment, batches_ever=1, is_founding=True)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.create_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
