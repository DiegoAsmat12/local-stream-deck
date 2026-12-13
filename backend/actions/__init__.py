from fastapi import APIRouter
from .cinema import router as cinema_router
from .dvd import router as dvd_router
from .chat_pets import router as chat_pets_router
from .tts import router as tts_router
from .notifications import router as notifications_router
actions_router = APIRouter()


actions_router.include_router(cinema_router)
actions_router.include_router(dvd_router)
actions_router.include_router(chat_pets_router)
actions_router.include_router(tts_router)
actions_router.include_router(notifications_router)