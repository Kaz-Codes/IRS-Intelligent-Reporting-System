from app.auth.passwords import verify_password

from app.accounts.models import User
from app.auth.cookie import COOKIE_NAME, cookie_attributes
from app.auth.create_token import create_token
from app.auth import session_activity
from app.auth.router import router
from app.database import SessionLocal
from app.enums import LogAction
from app.logs.helpers import serialize_log, write_log
from app.logs.manager import manager
from fastapi import Response, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
import logging

logger = logging.getLogger(__name__)


TOKEN_HOURS = 3


def _same(stored, given) -> bool:
    return verify_password(stored, given)


class LoginSchema(BaseModel):
    username: str
    password: str


@router.post("/login")
async def login(credentials: LoginSchema, response: Response):
    db = SessionLocal()

    try:
        user = db.execute(
            select(User).where(User.username == credentials.username)
        ).scalar_one_or_none()

        if user is None or not _same(user.password, credentials.password):
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=403,
                detail="Account is inactive"
            )

        token, jti = create_token(
            {
                "id": user.id,
            }
        )
        
        
        session_activity.seed(jti)

        response.set_cookie(
            key=COOKIE_NAME,
            value=token,
            max_age=TOKEN_HOURS * 60 * 60,
            **cookie_attributes()
        )

        log = write_log(
            db, user.id, user.username, LogAction.LOGIN.value,
            method="POST", path="/auth/login", status_code=200,
            entity_type="auth", detail="Logged in"
        )

        await manager.broadcast(user.id, serialize_log(log))


        return {
            "status": 200,
            "message": "Logged in",
            "data": {
                "id": user.id,
                "username": user.username,
                "is_admin": user.is_admin,
                "permissions": [p.name for p in user.permissions],
            }
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.auth.login")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
