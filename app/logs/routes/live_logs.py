from app.auth.verify_token import verify_token
from app.database import SessionLocal
from app.auth.authorize_user import require_admin
from app.logs.manager import manager
from app.logs.routes.router import router
from fastapi import WebSocket, WebSocketDisconnect


def _is_admin(token):
    if not token:
        return False

    db = SessionLocal()

    try:
        payload = verify_token(token)
        
        require_admin(payload, db)
        return True

    except Exception:
        return False

    finally:
        db.close()


@router.websocket("/ws")
async def live_logs_all(websocket: WebSocket):
    token = websocket.cookies.get("access_token")

    if not _is_admin(token):
        await websocket.close(code=1008)
        return

    await manager.connect_global(websocket)

    try:
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect_global(websocket)

    except Exception:
        manager.disconnect_global(websocket)


@router.websocket("/ws/{user_id}")
async def live_logs(websocket: WebSocket, user_id: int):
    token = websocket.cookies.get("access_token")

    if not _is_admin(token):
        
        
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
