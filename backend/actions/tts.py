import os
import httpx
from fastapi import APIRouter
from pydantic import BaseModel
import re
from tts_manager import tts_manager
from dotenv import load_dotenv

load_dotenv()

router = APIRouter(prefix="/actions/tts", tags=["TTS actions"])

VOICEBOX_URL = os.getenv("VOICEBOX_URL", "http://127.0.0.1:17493")
MODEL = "qwen-tts-0.6B"

PRESETS = {
    "normal": {"model": MODEL, "voice": "ESP"},
    "susurro": {"model": MODEL, "voice": "ESP_LOW"},
    "epico": {"model": MODEL, "voice": "ESP_EPIC"},
    "ebrio": {"model": MODEL, "voice": "ESP_DRUNK"},
    "risa": {"model": MODEL, "voice": "ESP_LAUGH"}
}

http_client = httpx.AsyncClient(timeout=90.0)

def parse_message(raw_text: str) -> list[tuple[dict, str]]:
    parts = re.split(r"(\[[a-zA-Záéíóúñ]+\])", raw_text.strip())
    segments = []

    current_tag = "normal"
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if part.startswith("[") and part.endswith("]"):
            tag = part[1:-1].lower()
            if tag in PRESETS:
                current_tag = tag
            continue

        text = part
        if current_tag == "risa":
            text = f"¡Ja, ja, ja! {part}"
        elif current_tag == "ebrio":
            text = f"Ehm... {part}..."

        segments.append((PRESETS[current_tag], text))

    return segments

async def generator_function_voicebox(config: dict, txt: str) -> bytes:
    payload = {
        "model": config["model"],
        "voice": config["voice"],
        "input": txt,
        "language": "es",
        "response_format": "wav"
    }
    response = await http_client.post(f"{VOICEBOX_URL}/v1/audio/speech", json=payload)
    response.raise_for_status()
    return response.content

class TTSRequest(BaseModel):
    user: str
    message: str

@router.post("")
async def queue_tts(body: TTSRequest):
    segments = parse_message(body.message)
    await tts_manager.push_segments(body.user, segments, body.message)

    return {
        "status": "ok",
        "user": body.user,
        "wait_queue": tts_manager.segment_queue.qsize()
    }


@router.post("/skip")
async def skip_tts():
    tts_manager.skip()
    return {"status": "ok"}