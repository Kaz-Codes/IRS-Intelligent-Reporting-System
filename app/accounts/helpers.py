from datetime import datetime, timezone

from sqlalchemy import select
from fastapi import HTTPException

from app.accounts.models import Permission
from app.accounts.permissions import ALL_PERMISSIONS_SET


def check_existence(entity_id, model, db):
    entity = db.execute(
        select(model).where(model.id == entity_id)
    ).scalar_one_or_none()

    if entity is None:
        raise HTTPException(
            status_code=404,
            detail="Entity not found"
        )

    return entity


def serialize_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "password": "",
        "is_admin": user.is_admin,
        "permissions": [p.name for p in user.permissions],
        "is_active": user.is_active,
        "notification_tier": user.notification_tier,
        "phone_number": user.phone_number,
        "whatsapp_opted_in": user.whatsapp_opted_in,


        "whatsapp_opted_in_at": (
            user.whatsapp_opted_in_at.isoformat()
            if user.whatsapp_opted_in_at else None
        ),
    }


def apply_notification_settings(db, user, schema, acting_user):
    if schema.notification_tier != user.notification_tier:
        if not acting_user.is_admin:
            raise HTTPException(
                status_code=403,
                detail="Only an admin may change a notification tier"
            )

        user.notification_tier = schema.notification_tier

    user.phone_number = schema.phone_number

    opted_in = bool(schema.whatsapp_opted_in)

    if opted_in and not user.phone_number:
        raise HTTPException(
            status_code=400,
            detail="A phone number is required to opt in to WhatsApp alerts"
        )

    if opted_in:


        if not user.whatsapp_opted_in:
            user.whatsapp_opted_in_at = datetime.now(timezone.utc)
    else:
        user.whatsapp_opted_in_at = None

    user.whatsapp_opted_in = opted_in


def apply_account_access(db, user, is_admin, permission_names):
    user.is_admin = is_admin

    if is_admin:
        user.permissions = []
        return

    names = list(dict.fromkeys(permission_names or []))  

    if not names:
        raise HTTPException(
            status_code=400,
            detail="At least one permission must be assigned to the user"
        )

    unknown = [n for n in names if n not in ALL_PERMISSIONS_SET]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown permission(s): {', '.join(unknown)}"
        )

    user.permissions = db.execute(
        select(Permission).where(Permission.name.in_(names))
    ).scalars().all()
