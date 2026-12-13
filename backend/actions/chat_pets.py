from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from ws_manager import WSManager
from overlay_manager import overlay_manager
import asyncio
import random
import time


ws_manager = WSManager(tag="pets")

router = APIRouter(prefix="/actions/chat-pets", tags=["Chat Pets"])

GACHA = ["mouse", "mug", "duck"]
WEIGHTS = [60.0, 35.0, 5.0]

PET_SCENE = "FX_PETS"

active_pets :dict[str, dict] = {}

class RedeemRequest(BaseModel):
    user: str
    display_name: str
    color: str = "#ffffff"
    duration: float = 300.0

class MessageRequest(BaseModel):
    user: str
    message: str


async def _expire_pet(user:str):
    # await asyncio.sleep(duration) #Error de codigo, no estamos sumando tiempo, estamos reiniciando


    while True:
        entry = active_pets.get(user)
        if not entry:
            return

        remaining = entry["expires_at"] - time.perf_counter()

        if remaining <= 0:
            break

        await asyncio.sleep(remaining)

    entry = active_pets.pop(user, None)

    if entry:
        await ws_manager.broadcast({
            "event": "kill",
            "user": user
        })

    if not active_pets:
        overlay_manager.unmount(PET_SCENE)

# Levanta conexion websocket con el cliente
@router.websocket("/ws")
async def chat_pet_ws(websocket: WebSocket):
    await ws_manager.connect(websocket)

    # INSTANTIATE ALL ON RENDER
    for user, info in list(active_pets.items()):
        await websocket.send_json({
            "event": "redeem",
            "user": user,
            "display_name": info["display_name"],
            "color": info["color"],
            "pet": info["pet"],
            "is_legendary": info["pet"] == "duck",
            "reroll": info["reroll"]
        })

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)


@router.post("/redeem")
async def redeem_pet(request: RedeemRequest):
    user = request.user.lower()
    was_empty = len(active_pets) == 0
    now = time.perf_counter()

    exists = active_pets.get(user)
    reroll = 0
    expires_at = 0

    if(exists):
        pet_type = exists["pet"]
        reroll = exists["reroll"]
        if exists["reroll"] < 5:
            pet_type = random.choices(GACHA, weights=WEIGHTS, k=1)[0]
            reroll +=1

        expires_at = exists["expires_at"] + request.duration
        task = exists["task"]

    else:
        pet_type = random.choices(GACHA, weights=WEIGHTS, k=1)[0]
        expires_at = now + request.duration
        task = asyncio.create_task(_expire_pet(user))

    active_pets[user] = {
        "pet": pet_type, 
        "task": task, 
        "display_name": request.display_name or request.user, 
        "color": request.color, 
        "reroll": reroll,
        "expires_at": expires_at
    }

    if was_empty:
        overlay_manager.mount(PET_SCENE)

    await ws_manager.broadcast({
        "event": "redeem",
        "user": user,
        "display_name": request.display_name or request.user,
        "color": request.color,
        "pet": pet_type,
        "is_legendary": pet_type == "duck",
        "reroll": reroll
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