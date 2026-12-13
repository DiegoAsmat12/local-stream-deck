from fastapi import WebSocket

class WSManager:
    def __init__(self, tag: str | None = None):
        self.active_connections: list[WebSocket] = []
        self.tag = tag

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    async def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, payload: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(payload)
            except Exception:
                self.disconnect(websocket=connection)

        