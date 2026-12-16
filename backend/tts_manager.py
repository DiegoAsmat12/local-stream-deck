import io
import asyncio
import numpy as np
import os

import sounddevice as sd
import soundfile as sf

from typing import Callable, Awaitable, Literal
import threading
from utils.tss.effects import AudioEffectFn

AUDIO_ENV_LOCK = threading.Lock()

APP_NAME = "tts_stream"
SINK_NAME = "TTS_Stream"


GeneratorFunction = Callable[[dict, str], Awaitable[bytes]] # Queremos que los audios esten en ram para que no generen basura local
SendNotification = Callable[[Literal["follow", "sub", "tts"], str, str, str | None, bool], Awaitable[str]]
EndNotification = Callable[[str], None]

# DEPRECATED
def _change_sampledata(data: np.ndarray, original_samplerate: int, target_samplerate: int):
    if original_samplerate == target_samplerate or len(data) == 0:
        return data

    new_size = int(round(len(data) * target_samplerate / original_samplerate))

    old = np.linspace(0.0, 1.0, len(data), endpoint=False)
    new = np.linspace(0.0, 1.0, new_size, endpoint=False)

    if data.ndim == 1:
        return np.interp(new, old, data).astype(np.float32)

    channels = [np.interp(new, old, data[:, ch]) for ch in range(data.shape[1])]

    return np.column_stack(channels).astype(np.float32)


class TTSManager:
    def __init__(self, device_id:int):
        self.device_id = device_id
        self.segment_queue: asyncio.Queue[tuple[str, list[tuple[dict, str]], str, AudioEffectFn]] | None = None
        self.tts_queue: asyncio.Queue[tuple[list[str, list[bytes], str]]] | None = None
        self.generator_function: GeneratorFunction | None = None
        self.send_notification: SendNotification | None = None
        self.end_notification: EndNotification | None = None
        self._tasks: list[asyncio.Task] = []
        self._skip_actual = False

    async def start(self, gen_func: GeneratorFunction, send_notif_func: SendNotification, end_notif_func: EndNotification):
        self.generator_function = gen_func
        self.send_notification = send_notif_func
        self.end_notification = end_notif_func
        self.tts_queue = asyncio.Queue()
        self.segment_queue = asyncio.Queue()

        self._tasks = [
            asyncio.create_task(self._generator()),
            asyncio.create_task(self._reproducer())
        ]


    async def stop(self):
        for task in self._tasks:
            task.cancel()

    # Funcion para poner en cola los tramos
    async def push_segments(self, user: str, segments: list[tuple[dict, str]], full_text: str, effects_fn: AudioEffectFn):
        if not segments:
            return
        await self.segment_queue.put((user, segments, full_text, effects_fn))

    def skip(self):
        self._skip_actual = True
        sd.stop()

    async def _generator(self):
        while True:
            user, segments, full_text, effects_fn = await self.segment_queue.get()

            try:
                complete_wavs: list[bytes] = []

                for cfg, txt in segments:
                    wav_bytes = await self.generator_function(cfg, txt)
                    if effects_fn is not None:
                        wav_bytes = await effects_fn(wav_bytes)

                    complete_wavs.append(wav_bytes)

                await self.tts_queue.put((user, complete_wavs, full_text))
            except Exception as e:
                print(f"[TTS Error Generador] ({user}): {e}")

            finally:
                self.segment_queue.task_done()


    def _reproduce_audio(self, wav_bytes: bytes):
        data, samplerate = sf.read(io.BytesIO(wav_bytes), dtype="float32") # samplerate 24000 hz

        # target_sr = int(sd.query_devices(self.device_id, "output")["default_samplerate"]) # 48000 hz
        # new_data = _change_sampledata(data, target_sr, samplerate)
        sd.play(data, samplerate)
        sd.wait()


    async def _reproducer(self):
        while True:
            user, wavs, full_text = await self.tts_queue.get()
            self._skip_actual = False
            notif_id = None
            try:
                # asyncio.sleep(0.5) # Depende de la duracion de la notificacion
                notif_id = await self.send_notification("tts", user, full_text, None, True)

                for wav_bytes in wavs:
                    if self._skip_actual:
                        break
                    await asyncio.to_thread(self._reproduce_audio, wav_bytes)
            except Exception as e:
                print(f"TTS Error on Producer: ({user}): {e}")
            finally:
                print("Terminamos con la reproduccion")
                self.tts_queue.task_done()
                await self.end_notification(notif_id)


tts_manager = TTSManager(device_id=17) # Escoge el canal sounddevice (El mio es 17 [para pulse])