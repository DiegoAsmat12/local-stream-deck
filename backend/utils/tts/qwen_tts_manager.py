import io
import asyncio
import torch
import soundfile as sf
from pathlib import Path

VOICE_REFS = {
    "ESP": {
        "audio": "assets/voices/ESP_normal.wav",
        "text": "Hola a todos, bienvenidos al directo de hoy, pónganse cómodos que ya empezamos."
    },
    "ESP_LOW": {
        "audio": "assets/voices/ESP_susurro.wav",
        "text": "Oye... acércate un segundo... te voy a contar un secreto que nadie más sabe... ¡Estamos en directo!"
    },
    "ESP_LAUGH": {
        "audio": "assets/voices/ESP_risa.wav",
        "text": "¡Ja, ja, ja! ¡No puede ser en serio! ¡Otra vez volviste a caer en la misma trampa, ja, ja!"
    },
    "ESP_EPIC": {
        "audio": "assets/voices/ESP_epico.wav",
        "text": "¡Prepárense guerreros! ¡Hoy comienza la batalla definitiva por la gloria del canal y el directo!"
    },
    "ESP_DRUNK": {
        "audio": "assets/voices/ESP_drunk.wav",
        "text": "Ehhh... no, no, yo estoy... yo estoy re bien, hermano, no te preocupesss... ¡salud por el chaaat, carajo...!"
    }
}

class QwenTTS:
    def __init__(self, model_id: str= "Qwen/Qwen3-TTS-12Hz-0.6B-Base"):
        self.model_id = model_id
        self.model = None
        self._lock = asyncio.Lock()

    def load(self):
        from qwen_tts import Qwen3TTSModel

        self.model = Qwen3TTSModel.from_pretrained(
            self.model_id,
            device_map="cuda:0",
            dtype=torch.bfloat16,
            # attn_implementation="flash_attention_2",
        )

    def write_wav_to_buffer(self, voice: dict, text: str):
        ref = VOICE_REFS[voice]

        with torch.inference_mode():
            wavs, sr = self.model.generate_voice_clone(
                text=text,
                language="Spanish",
                ref_audio=ref["audio"],
                ref_text=ref["text"],
                max_new_tokens=512
            )

            buffer = io.BytesIO()
            sf.write(buffer, wavs[0], sr, format="WAV", subtype="PCM_16")
            return buffer.getvalue()
 
    async def generate(self, config: dict, text: str) -> bytes:
        if self.model is None:
            raise RuntimeError("QwenTTS not loaded")

        voice = config["voice"]

        async with self._lock:
            wav_bytes = await asyncio.to_thread(self.write_wav_to_buffer, voice=voice, text=text)
            return wav_bytes

qwen_tts_manager = QwenTTS()