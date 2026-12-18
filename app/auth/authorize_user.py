from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.accounts.models import User
from fastapi import HTTPException


def _load_active_user(user_data, db):
    
    
    if isinstance(user_data, dict):
        user_id = user_data.get("id")
    else:
        user_id = getattr(user_data, "id", None)

    user = db.execute(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.permissions))
    ).scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User no longer exists"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account is inactive"
        )

    return user


def authorize(user_data, permissions, db):


    user = _load_active_user(user_data, db)

    if user.is_admin:
        return user

    needed = [permissions] if isinstance(permissions, str) else list(permissions)
    held = {p.name for p in user.permissions}

    if not any(name in held for name in needed):
        raise HTTPException(
            status_code=403,
            detail="Not authorized"
        )

    return user


def require_admin(user_data, db):


    user = _load_active_user(user_data, db)

    if not user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin only"
        )

    return user
