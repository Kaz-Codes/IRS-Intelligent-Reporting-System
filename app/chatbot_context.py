import os
import time
from typing import Optional

from jose import jwt

CONTEXT_HEADER = "X-Assistant-Context"
AUDIENCE = "irs-assistant"
ALGORITHM = "HS256"
LIFETIME_S = 60
SECRET_SETTING = "INTERNAL_SERVICE_KEY"


class ContextKeyMissing(RuntimeError):
    pass


def configured_key() -> Optional[str]:
    value = (os.getenv(SECRET_SETTING) or "").strip()
    return value or None


def sign(user, *, key: Optional[str] = None, now: Optional[float] = None) -> str:

    secret = key if key is not None else configured_key()
    if not secret:
        raise ContextKeyMissing(SECRET_SETTING)
    issued = int(now if now is not None else time.time())
    claims = {
        "sub": str(user.id),
        "name": user.username,
        "is_admin": bool(user.is_admin),
        "perms": sorted({p.name for p in user.permissions}),
        "aud": AUDIENCE,
        "iat": issued,
        "exp": issued + LIFETIME_S,
    }
    return jwt.encode(claims, secret, algorithm=ALGORITHM)
