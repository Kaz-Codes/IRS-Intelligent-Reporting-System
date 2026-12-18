from app.logistics.routes.router import router
from app.logistics import packing_progress
from app.notifications.lifecycle import notify_status_changed, notify_completed
from app.logistics.helpers import order_reference
from app.enums import LogisticsStatus
from app.logistics.schemas import LogisticsConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_LOGISTICS
from app.logistics.helpers import (
    updated_fields, updated_group_fields, apply_updates,
    new_children_to_add, updated_children, delete_missing,
    add_in_consignment_change_history, add_in_status_change_history,
    create_child_objects, fetch_consignment, resolve_customer_id,
    stamp_trucking_handoff, record_rfd_change, recompute_job_derived, recompute_package_derived, recompute_hub_charges,
    recompute_package_numbers, find_or_create_container,
    sync_package_container_assignments, clear_deleted_container_assignments,
)
from app.logistics import batching
from app.logistics.models import (
    LogisticsJob, LogisticsJobItem, LogisticsPackage, LogisticsContainer,
)
from app.logistics.serializers import serialize_consignment, serialize_many, serialize_jobs
import logging

logger = logging.getLogger(__name__)


def _notify_status_lifecycle(db, updation_dict, consignment):
    try:
        change = updation_dict.get("current_status")

        if not change:
            return

        old_status = change.get("old_value")
        new_status = change.get("new_value")

        if not new_status or old_status == new_status:
            return

        reference = order_reference(consignment)
        party = consignment.order_group.customer_name or "unknown customer"

        if new_status == LogisticsStatus.DELIVERED.value:
            notify_completed(
                db, "logistics", consignment.id,
                reference=reference, party=party, status=new_status,
            )
            return

        notify_status_changed(
            db, "logistics", consignment.id,
            reference=reference,
            old_status=old_status,
            new_status=new_status,
        )

    except Exception:
        logger.exception(
            "Could not raise the lifecycle notification for order %s — "
            "swallowed; the update itself is already committed",
            getattr(consignment, "id", None),
        )


@router.put("/{consignment_id}")
def update_consignment(
        consignment_data : LogisticsConsignmentSchema,
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_EDIT_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )


        if consignment.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This order is closed. An admin must reopen it before it can be edited."
            )

        order_group = consignment.order_group


        updation_dict = updated_fields(consignment, consignment_data, db)
        group_updation_dict = updated_group_fields(order_group, consignment_data)

        
        new_job_schemas = new_children_to_add(consignment_data.jobs)
        new_packages = new_children_to_add(consignment_data.packages)
        new_containers = new_children_to_add(consignment_data.containers)


        job_updates = updated_children(order_group.jobs, consignment_data.jobs, exclude={"items"})
        package_updates = updated_children(consignment.packages, consignment_data.packages)


        container_updates = updated_children(
            consignment.containers, consignment_data.containers, exclude={"package_ids"}
        )

        
        present_job_ids = [j.id for j in (consignment_data.jobs or []) if j.id is not None]
        present_package_ids = [p.id for p in (consignment_data.packages or []) if p.id is not None]
        present_container_ids = [c.id for c in (consignment_data.containers or []) if c.id is not None]

        deleted_jobs = delete_missing(
            present_job_ids, LogisticsJob, LogisticsJob.order_group_id, order_group.id, LogisticsJob.id, db
        )
        deleted_packages = delete_missing(
            present_package_ids, LogisticsPackage, LogisticsPackage.consignment_id, consignment.id, LogisticsPackage.id, db
        )
        deleted_containers = delete_missing(
            present_container_ids, LogisticsContainer, LogisticsContainer.consignment_id, consignment.id, LogisticsContainer.id, db
        )


        clear_deleted_container_assignments(db, deleted_containers)


        batching.assert_may_edit_group(
            db, consignment, group_updation_dict, new_job_schemas, job_updates, deleted_jobs
        )


        created_jobs = create_child_objects(new_job_schemas, LogisticsJob)
        created_packages = create_child_objects(new_packages, LogisticsPackage)

        for job, job_schema in zip(created_jobs, new_job_schemas):
            job.job_items = create_child_objects(job_schema.items, LogisticsJobItem)
            order_group.jobs.append(job)
        for package in created_packages:
            consignment.packages.append(package)


        resolved_new_containers = [
            find_or_create_container(db, c.container_no, c.container_type, consignment.id)
            for c in new_containers
        ]
        for container in resolved_new_containers:
            if container.consignment_id == consignment.id and container not in consignment.containers:
                consignment.containers.append(container)


        jobs_by_id = {job.id: job for job in order_group.jobs}
        job_updates_by_id = {u["id"]: u for u in job_updates}
        item_updates_by_job = {}

        for job_schema in (consignment_data.jobs or []):
            if job_schema.id is None:
                continue  
            job = jobs_by_id.get(job_schema.id)
            if job is None:
                continue

            new_item_schemas = new_children_to_add(job_schema.items)
            item_updates = updated_children(job.job_items, job_schema.items)
            present_item_ids = [i.id for i in (job_schema.items or []) if i.id is not None]

            deleted_items = delete_missing(
                present_item_ids, LogisticsJobItem, LogisticsJobItem.job_id, job.id, LogisticsJobItem.id, db
            )
            created_items = create_child_objects(new_item_schemas, LogisticsJobItem)
            for item in created_items:
                job.job_items.append(item)


            db.flush()

            if new_item_schemas or item_updates or deleted_items:
                entry = job_updates_by_id.get(job.id)
                if entry is None:
                    entry = {"id": job.id}
                    job_updates.append(entry)
                    job_updates_by_id[job.id] = entry
                entry["new_items"] = serialize_many(created_items)
                entry["deleted_items"] = serialize_many(deleted_items)
                entry["items"] = item_updates

            item_updates_by_job[job.id] = item_updates

        db.flush()


        newly_created_containers = [c for c in resolved_new_containers if c.consignment_id == consignment.id]


        combined_updation_dict = {**updation_dict, **group_updation_dict}

        
        add_in_consignment_change_history(
            combined_updation_dict,
            serialize_jobs(created_jobs), serialize_many(created_packages), serialize_many(newly_created_containers),
            deleted_jobs, deleted_packages, deleted_containers,
            job_updates, package_updates, container_updates,
            consignment, user, db
        )

        add_in_status_change_history(updation_dict, consignment, user, db)


        apply_updates(updation_dict, consignment)
        apply_updates(group_updation_dict, order_group)


        stamp_trucking_handoff(updation_dict, consignment)


        record_rfd_change(updation_dict, consignment, user)


        resolve_customer_id(order_group, db)


        packages_map = {package.id: package for package in consignment.packages}
        containers_map = {container.id: container for container in consignment.containers}

        for updated_job in job_updates:
            row = jobs_by_id.get(updated_job.get("id"))
            if row:
                apply_updates(updated_job, row)

        for updated_package in package_updates:
            row = packages_map.get(updated_package.get("id"))
            if row:
                apply_updates(updated_package, row)

        for updated_container in container_updates:
            row = containers_map.get(updated_container.get("id"))
            if row:
                apply_updates(updated_container, row)

        
        for job_id, item_updates in item_updates_by_job.items():
            job = jobs_by_id.get(job_id)
            if not job:
                continue
            items_map = {item.id: item for item in job.job_items}
            for updated_item in item_updates:
                row = items_map.get(updated_item.get("id"))
                if row:
                    apply_updates(updated_item, row)


        for job in order_group.jobs:
            recompute_job_derived(job)


        for package in consignment.packages:
            recompute_package_derived(package, consignment)
        
        recompute_hub_charges(consignment)


        db.flush()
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


        new_container_iter = iter(resolved_new_containers)
        container_id_to_package_ids = {}
        for container_schema in (consignment_data.containers or []):
            if container_schema.id is not None:
                container_id_to_package_ids[container_schema.id] = container_schema.package_ids
            else:
                resolved = next(new_container_iter, None)
                if resolved is not None:
                    container_id_to_package_ids[resolved.id] = container_schema.package_ids
        sync_package_container_assignments(consignment, container_id_to_package_ids)

        
        packing_progress.recompute(db, consignment.order_group_id)

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        
        _notify_status_lifecycle(db, updation_dict, consignment)

        is_founding = batching.is_current_founding(db, consignment)
        batches_ever = batching.group_batch_count(db, consignment.order_group_id)

        return {
            "status_code":200,
            "detail":"Order updated",
            "data":serialize_consignment(consignment, batches_ever=batches_ever, is_founding=is_founding)
        }

    except HTTPException:
        db.rollback()
        raise

    except batching.LogisticsBatchError as e:
        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.update_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
