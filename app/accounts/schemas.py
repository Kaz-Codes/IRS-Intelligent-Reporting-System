import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.enums import NotificationTier


E164 = re.compile(r"^\+[1-9]\d{6,14}$")

_TIERS = {t.value for t in NotificationTier}


class UserSchema(BaseModel):


    username: str = Field(..., max_length=255, min_length=1)


    password: str = Field(..., max_length=255)


    is_admin: bool = False
    permissions: list[str] = Field(default_factory=list)


    is_active: bool = True


    notification_tier: str = NotificationTier.OPERATIONAL.value

    phone_number: Optional[str] = None


    whatsapp_opted_in: bool = False

    @field_validator("notification_tier")
    @classmethod
    def _known_tier(cls, value):
        if value not in _TIERS:
            raise ValueError(
                f"Unknown notification tier {value!r} — expected one of: "
                + ", ".join(sorted(_TIERS))
            )
        return value

    @field_validator("phone_number")
    @classmethod
    def _e164(cls, value):


        if value is None:
            return None

        value = value.strip()

        if not value:
            return None

        if not E164.match(value):
            raise ValueError(
                "Phone number must be in E.164 format — a leading '+' "
                "followed by digits only, e.g. +923001234567"
            )

        return value
