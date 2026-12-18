from app.auth.passwords import hash_password
from app.accounts.routes.router import router
from app.accounts.schemas import UserSchema
from app.database import SessionLocal
from app.accounts.models import User
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from fastapi import Request, HTTPException
from sqlalchemy import select
from app.accounts.helpers import (
    serialize_user, apply_account_access, apply_notification_settings,
)
import logging

logger = logging.getLogger(__name__)


@router.post("/")
async def create_user(user_schema : UserSchema, request: Request):
    db = SessionLocal()

    try:
        request_user_data = authenticate(request)


        acting_user = require_admin(request_user_data, db)

        
        user_exists = db.execute(
            select(User).where(User.username == user_schema.username)
        ).scalar_one_or_none()

        if user_exists:
            raise HTTPException(
                status_code=400,
                detail = "Username already exists"
            )

        if not user_schema.password:
            raise HTTPException(status_code=422, detail="Password required")
        user = User(
            username = user_schema.username,
            password = hash_password(user_schema.password),
            is_active = user_schema.is_active,
        )
        
        apply_account_access(db, user, user_schema.is_admin, user_schema.permissions)


        apply_notification_settings(db, user, user_schema, acting_user)

        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "status":201,
            "message": "User created",
            "data": serialize_user(user)
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.accounts.routes.create_user")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
