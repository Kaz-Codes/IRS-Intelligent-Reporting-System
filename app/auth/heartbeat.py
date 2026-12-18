from fastapi import Request
from app.auth.authenticate_user import authenticate
from app.auth import session_activity
from app.auth.router import router


@router.post("/heartbeat")
async def heartbeat(request: Request):
    payload = authenticate(request)   
    jti = payload.get("jti")
    if jti:
        session_activity.touch(jti)
    return {"status": 200}
