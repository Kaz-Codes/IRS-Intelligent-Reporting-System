import logging
import os
from typing import Any, Mapping, Optional

from fastapi import HTTPException

from backend.context.permissions import KNOWN_PERMISSIONS, modules_of
from backend.context.user import UserContext

CONTEXT_HEADER = "X-Assistant-Context"
AUDIENCE = "irs-assistant"
ALGORITHM = "HS256"
SECRET_SETTING = "INTERNAL_SERVICE_KEY"

ANON = "Sign in to use the assistant."

log = logging.getLogger(__name__)

_warned_no_secret = False


class InvalidContext(Exception):
    pass


def secret() -> Optional[str]:
    value = (os.getenv(SECRET_SETTING) or "").strip()
    return value or None


def _report_no_secret() -> None:
    global _warned_no_secret
    if not _warned_no_secret:
        _warned_no_secret = True
        log.error(
            "%s is not set, so no user can be identified: every assistant request "
            "except /health is refused with 401. Set it in chatbot_backend/.env to the "
            "same value as in the ERP's .env.", SECRET_SETTING)


def check_secret_at_startup() -> None:

    if secret() is None:
        _report_no_secret()


def verify_context(token: str, key: str) -> UserContext:


    if not token or not key:
        raise InvalidContext("no context")
    try:
        from jose import jwt

        claims: Mapping[str, Any] = jwt.decode(
            token, key, algorithms=[ALGORITHM], audience=AUDIENCE,
            options={"require_exp": True, "require_aud": True, "require_sub": True})
    except Exception as exc:
        raise InvalidContext(type(exc).__name__) from None
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        raise InvalidContext("no user id") from None
    perms = claims.get("perms")
    if not isinstance(perms, list) or not isinstance(claims.get("is_admin"), bool):
        raise InvalidContext("malformed")
    held = frozenset(p for p in perms if isinstance(p, str) and p in KNOWN_PERMISSIONS)
    is_admin = claims["is_admin"]
    name = claims.get("name")
    return UserContext(user_id=user_id, display_name=name if isinstance(name, str) else None,
                       role="admin" if is_admin else None, modules=modules_of(held),
                       is_admin=is_admin, permissions=held)


def require_user(request) -> UserContext:


    key = secret()
    if key is None:
        _report_no_secret()
        raise HTTPException(status_code=401, detail=ANON)
    try:
        return verify_context(request.headers.get(CONTEXT_HEADER) or "", key)
    except InvalidContext:
        raise HTTPException(status_code=401, detail=ANON) from None
