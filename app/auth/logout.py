from app.accounts.models import User
from app.auth.cookie import COOKIE_NAME, cookie_attributes
from app.auth.verify_token import verify_token
from app.auth import session_activity
from app.auth.router import router
from app.database import SessionLocal
from app.enums import LogAction
from app.logs.helpers import serialize_log, write_log
from app.logs.manager import manager
from fastapi import Request, Response, HTTPException
import logging

logger = logging.getLogger(__name__)


@router.post("/logout")
async def logout(request: Request, response: Response):
    db = SessionLocal()

    try:
        token = request.cookies.get("access_token")
        payload = verify_token(token) if token else None

        user_id = payload.get("id") if payload else None
        jti = payload.get("jti") if payload else None

        if jti:
            session_activity.forget(jti)

        user = db.get(User, user_id) if user_id is not None else None

        
        response.delete_cookie(key=COOKIE_NAME, **cookie_attributes())

        log = write_log(
            db, user_id, user.username if user else None,
            LogAction.LOGOUT.value,
            method="POST", path="/auth/logout", status_code=200,
            entity_type="auth", detail="Logged out"
        )

        if user_id is not None:
            await manager.broadcast(user_id, serialize_log(log))

        return {
            "status": 200,
            "message": "Logged out"
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.auth.logout")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
