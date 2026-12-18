from fastapi import WebSocket


class NotificationManager:
    def __init__(self):
        
        
        self.watchers: dict[int, list[WebSocket]] = {}

    async def connect(self, user_id, websocket):
        await websocket.accept()
        self.watchers.setdefault(user_id, []).append(websocket)

    def disconnect(self, user_id, websocket):
        sockets = self.watchers.get(user_id, [])

        if websocket in sockets:
            sockets.remove(websocket)


        if not sockets:
            self.watchers.pop(user_id, None)


    async def broadcast(self, user_ids, message):
        for user_id in user_ids:
            
            
            for websocket in list(self.watchers.get(user_id, [])):
                try:
                    await websocket.send_json(message)
                except Exception:
                    self.disconnect(user_id, websocket)


manager = NotificationManager()
