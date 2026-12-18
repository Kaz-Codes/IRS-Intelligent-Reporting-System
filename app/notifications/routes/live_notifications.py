import logging

from fastapi import WebSocket, WebSocketDisconnect

from app.auth.authorize_user import _load_active_user
from app.auth.verify_token import verify_token
from app.database import SessionLocal
from app.notifications.manager import manager
from app.notifications.routes.router import router

logger = logging.getLogger(__name__)


def _authenticated_user_id(token):

    if not token:
        return None

    db = SessionLocal()

    try:
        payload = verify_token(token)


        user = _load_active_user(payload, db)
        return user.id

    except Exception:
        return None

    finally:
        db.close()


@router.websocket("/ws")
async def live_notifications(websocket: WebSocket):
    token = websocket.cookies.get("access_token")
    user_id = _authenticated_user_id(token)

    if user_id is None:
        
        await websocket.close(code=1008)
        return

    await manager.connect(user_id, websocket)

    try:
        
        
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)

    except Exception:
        manager.disconnect(user_id, websocket)
