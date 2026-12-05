from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from ws_manager import ws_manager
import asyncio
import random

router = APIRouter(prefix="/actions/chat-pets", tags=["Chat Pets"])

GACHA = ["mouse", "mug", "duck"]
WEIGHTS = [60.0, 35.0, 5.0]

active_pets :dict[str, dict] = {}

class RedeemRequest(BaseModel):
    user: str
    display_name: str
    color: str = "#ffffff"
    duration: float = 300.0

class MessageRequest(BaseModel):
    user: str
    message: str


async def _expire_pet(user:str, duration: float):
    await asyncio.sleep(duration)
    entry = active_pets.pop(user, None)

    if entry:
        await ws_manager.broadcast({
            "event": "kill",
            "user": user
        })

# Levanta conexion websocket con el cliente
@router.websocket("/ws")
async def chat_pet_ws(websocket: WebSocket):
    await ws_manager.connect(websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


@router.post("/redeem")
async def redeem_pet(request: RedeemRequest):
    user = request.user.lower()

    exists = active_pets.get(user)

    if(exists):
        exists["task"].cancel()
        pet_type = exists["pet"]
    else:
        pet_type = random.choices(GACHA, weights=WEIGHTS, k=1)[0]

    task = asyncio.create_task(_expire_pet(user, request.duration))

    active_pets[user] = {"pet": pet_type, "task": task }

    await ws_manager.broadcast({
        "event": "redeem",
        "user": user,
        "display_name": request.display_name or request.user,
        "color": request.color,
        "pet": pet_type,
        "is_legendary": pet_type == "duck"
    })

    return {"status": "ok", "user": user, "pet": pet_type}


@router.post("/message")
async def chat_message(request: MessageRequest):
    user = request.user.lower()

    if user not in active_pets:
        return {"status": "404"}

    await ws_manager.broadcast({
        "event": "message",
        "user": user,
        "message": request.message
    })

    return {"status": "ok"}