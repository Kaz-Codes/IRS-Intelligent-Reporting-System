from fastapi import Request, HTTPException
from app.auth.verify_token import verify_token
from app.auth import session_activity

def authenticate(request: Request):


    token = request.cookies.get("access_token")

    if not token:
        auth_header = request.headers.get("Authorization")

        if auth_header:
            token = auth_header.replace("Bearer ", "")

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Missing token"
        )

    payload = verify_token(token)


    jti = payload.get("jti")
    if jti and session_activity.is_idle(jti):
        raise HTTPException(
            status_code=401,
            detail="Session expired due to inactivity"
        )

    return payload
