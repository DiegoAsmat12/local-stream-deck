import os
import httpx
from fastapi import APIRouter
from pydantic import BaseModel
import re
from tts_manager import tts_manager
from dotenv import load_dotenv
from utils.tts.effects import EFFECTS, AudioEffectFn #Se podria crear un text effect para modificar el texto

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

def _split_chunks(text: str, max_chars: int = 120) -> list[str]:
    # Si encontramos puntuaciones, saltos de linea
    chunks = []
    sentences = re.split(r"(?<=[.¡!¿?\n])\s+", text.strip())
    current = ""


    for sentence in sentences:
        if not sentence:
            continue
        while len(sentence) > max_chars:
            cut = sentence.rfind(" ", 0, max_chars)
            cut = cut if cut != -1 else max_chars
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()

        if len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return chunks

def extract_effect(raw_text: str) -> tuple[AudioEffectFn | None, str]:
    text = raw_text.strip()
    match = re.match(r"^!([a-zA-Záéíóúñ]+)\s*(.*)$", text, flags=re.DOTALL)
    if match:
        effect_name = match.group(1).lower()
        if effect_name in EFFECTS:
            return EFFECTS[effect_name], match.group(2).strip()
    return None, text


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

        isFirst = True
        for chunk in _split_chunks(part):
            text = chunk
            if isFirst:
                if current_tag == "risa":
                    text = f"¡Ja, ja, ja! {text}"
                elif current_tag == "ebrio":
                    text = f"Ehm... {text}..."
                isFirst = False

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
    effects_fn, clean_text = extract_effect(raw_text=body.message)
    segments = parse_message(clean_text)
    await tts_manager.push_segments(body.user, segments, clean_text, effects_fn)

    return {
        "status": "ok",
        "user": body.user,
        "wait_queue": tts_manager.segment_queue.qsize()
    }


@router.post("/skip")
async def skip_tts():
    tts_manager.skip()
    return {"status": "ok"}