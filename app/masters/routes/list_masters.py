from app.auth.authenticate_user import authenticate
from app.database import SessionLocal
from app.masters.helpers import used_counts
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_MASTER
from app.masters.registry import get_master_config
from app.masters.routes.router import router
from app.masters.serializers import serialize
from app.dashboard.references import sql_search_clause
from fastapi import Request, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
import logging

logger = logging.getLogger(__name__)


@router.get("/{master}")
async def list_masters(master : str,
                       request: Request,
                       q : str = None,
                       include_inactive : bool = False,
                       unverified_only : bool = False,
                       page : int = 1,
                       page_size : int = 20):
    db = SessionLocal()

    try:
        request_user_data = authenticate(request)
        authorize(request_user_data, CAN_VIEW_MASTER, db)

        config = get_master_config(master)
        model = config["model"]
        columns = [getattr(model, field) for field in config["search_fields"]]

        conditions = []

        if not include_inactive:
            conditions.append(model.is_active == True)

        if unverified_only:
            conditions.append(model.is_verified == False)

        clause = sql_search_clause(q, *columns)
        if clause is not None:
            conditions.append(clause)


        if page < 1:
            page = 1
        if page_size < 1 or page_size > 100:
            page_size = 20

        total = db.execute(
            select(func.count()).select_from(model).where(*conditions)
        ).scalar()

        query = select(model).where(*conditions)


        if config["has_hs"]:
            query = query.options(selectinload(model.hs_codes))

        if master == "agent":
            query = query.options(selectinload(model.primary_port))

        rows = db.execute(
            query.order_by(model.name).limit(page_size).offset((page - 1) * page_size)
        ).scalars().all()

        counts = used_counts(master, [row.id for row in rows], db)

        records = [serialize(master, row, counts.get(row.id, 0)) for row in rows]

        total_pages = (total + page_size - 1) // page_size if total else 0

        return {
            "status": 200,
            "message": "Records fetched",
            "data": records,
            "total": total,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages,
            },
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.masters.routes.list_masters")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
