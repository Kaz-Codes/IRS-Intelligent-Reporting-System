from typing import Optional

from app.auth.authenticate_user import authenticate
from app.database import SessionLocal
from app.auth.authorize_user import require_admin
from app.logs.helpers import serialize_log
from app.logs.models import ActivityLog
from app.logs.routes.router import router
from fastapi import Request, HTTPException
from sqlalchemy import select
import logging

logger = logging.getLogger(__name__)


@router.get("/")
async def list_logs(request: Request,
                    user_id : Optional[int] = None,
                    limit : int = 100):
    db = SessionLocal()

    try:
        request_user_data = authenticate(request)
        require_admin(request_user_data, db)

        if limit < 1 or limit > 500:
            limit = 100

        query = select(ActivityLog)

        if user_id is not None:
            query = query.where(ActivityLog.user_id == user_id)

        query = query.order_by(ActivityLog.id.desc()).limit(limit)

        logs = db.execute(query).scalars().all()

        return {
            "status": 200,
            "message": "Logs fetched",
            "data": [serialize_log(log) for log in logs]
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logs.routes.list_logs")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
