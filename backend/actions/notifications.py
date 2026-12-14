from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from ws_manager import WSManager
from overlay_manager import overlay_manager
import uuid
from typing import Literal
import asyncio

router = APIRouter(prefix="/actions/notifications", tags=["Notifications"])

ws_manager = WSManager(tag="notifications")

NOTIFICATION_SCENE = "FX_NOTIFICATIONS"

DEFAULT_DURATION = {
    "follow": 4500,
    "sub": 4500,
    "tts": 5000
}

# Queue
current_notification: dict | None = None
pending_notifications: list[dict] = []
_notification_queue_task: asyncio.Task | None = None
_end_events: dict[str, asyncio.Event] = {}



class NotificationRequest(BaseModel):
    type: Literal["follow", "sub", "tts"]
    user: str
    message: str = ""
    tier: str | None = None


async def _process_queue():
    global current_notification, _notification_queue_task
    while True:
        while pending_notifications:
            item = pending_notifications.pop(0)
            current_notification = item
            overlay_manager.mount(NOTIFICATION_SCENE)

            if ws_manager.active_connections:
                await ws_manager.broadcast(item)

            if item["wait_signal"]:
                ev = _end_events.get(item["id"])
                if ev:
                    try:
                        await asyncio.wait_for(ev.wait(), timeout=30.0)
                    except asyncio.TimeoutError:
                        print("Timeout error")
                        pass
                    finally:
                        _end_events.pop(item["id"], None)
            else:
                duration_s = DEFAULT_DURATION[item["type"]] / 1000.0
                await asyncio.sleep(duration_s)

            if ws_manager.active_connections:
                await ws_manager.broadcast({"event": "notification_end", "id": item["id"]})

            current_notification = None
            await asyncio.sleep(0.4)

        # Drop SCENE
        await asyncio.sleep(2.0)

        if not pending_notifications and current_notification is None:
            overlay_manager.unmount(NOTIFICATION_SCENE)
            _notification_queue_task = None
            break


async def send_notification(
        notification_type: Literal["follow", "sub", "tts"],
        user: str,
        message: str = "",
        tier: str | None = None,
        wait_signal=False
):

    global _notification_queue_task

    notif_id = str(uuid.uuid4())

    payload = {
        "event": "notification",
        "id": notif_id,
        "type": notification_type,
        "user": user,
        "message": message,
        "tier": tier,
        "wait_signal": wait_signal
    }

    if wait_signal:
        _end_events[notif_id] = asyncio.Event()

    pending_notifications.append(payload)
    overlay_manager.mount(NOTIFICATION_SCENE)

    if _notification_queue_task is None or _notification_queue_task.done():
        _notification_queue_task = asyncio.create_task(_process_queue())

    return notif_id

async def end_notification(notification_id: str):
    ev = _end_events.get(notification_id)
    if ev:
        ev.set()

@router.websocket("/ws")
async def notifications_websocket(websocket: WebSocket):
    await ws_manager.connect(websocket)

    if current_notification is not None:
        await websocket.send_json(current_notification)

    try:
        while True:
            raw = await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)

@router.post("") # Por aca no pasa el TTS
async def push_notification(request: NotificationRequest):
    notif_id = await send_notification(
        notification_type=request.type,
        user=request.user,
        message=request.message,
        tier=request.tier,
        wait_signal=False
    )
    return {"status": "ok", "id": notif_id, "type": request.type, "user": request.user }