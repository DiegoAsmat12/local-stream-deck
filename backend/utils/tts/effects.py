import asyncio
import io
import wave
from typing import Awaitable, Callable


AudioEffectFn = Callable[[bytes], Awaitable[bytes]]
# TextEffect = Callable[[str], Awaitable[str]]


def _get_wav_sample_rate(wav_bytes: bytes) -> int:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        return wf.getframerate()


async def _run_ffmpeg_filter(wav_bytes: bytes, filter_complex: str) -> bytes:
    proc: asyncio.subprocess.Process = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-i", "pipe:0",
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-f", "wav",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    out_bytes, err_bytes = await proc.communicate(input=wav_bytes)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {err_bytes.decode()}")

    return out_bytes

async def effect_primordial(wav_bytes: bytes) -> bytes:
    sr = _get_wav_sample_rate(wav_bytes)
    filter_complex = (
        "[0:a]asplit=3[norm][low][high];"
        f"[low]asetrate={sr}*0.749,aresample={sr},atempo=1/0.749,adelay=15|15,volume=0.8[low_out];"
        f"[high]asetrate={sr}*1.260,aresample={sr},atempo=1/1.260,adelay=25|25,volume=0.55[high_out];"
        "[norm][low_out][high_out]amix=inputs=3:duration=longest:normalize=0[out]"
    )

    return await _run_ffmpeg_filter(wav_bytes, filter_complex)


EFFECTS: dict[str, AudioEffectFn] = {
    "primordial": effect_primordial
}
