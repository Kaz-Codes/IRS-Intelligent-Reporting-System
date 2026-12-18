from fastapi import WebSocket


class LogManager:
    def __init__(self):
        self.watchers : dict[int, list[WebSocket]] = {}
        self.global_watchers : list[WebSocket] = []


    async def connect(self, watched_user_id, websocket):
        await websocket.accept()
        self.watchers.setdefault(watched_user_id, []).append(websocket)

    def disconnect(self, watched_user_id, websocket):
        sockets = self.watchers.get(watched_user_id, [])

        if websocket in sockets:
            sockets.remove(websocket)


    async def connect_global(self, websocket):
        await websocket.accept()
        self.global_watchers.append(websocket)

    def disconnect_global(self, websocket):
        if websocket in self.global_watchers:
            self.global_watchers.remove(websocket)


    async def broadcast(self, watched_user_id, message):
        
        
        for websocket in list(self.watchers.get(watched_user_id, [])):
            try:
                await websocket.send_json(message)
            except Exception:
                self.disconnect(watched_user_id, websocket)

        for websocket in list(self.global_watchers):
            try:
                await websocket.send_json(message)
            except Exception:
                self.disconnect_global(websocket)


manager = LogManager()
