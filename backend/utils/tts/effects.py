import asyncio
import io
import wave
from typing import Awaitable, Callable
import soundfile as sf
import librosa
import numpy as np


# Escala del Autotune
C_MAJOR = {0, 2, 4, 5, 7, 9, 11}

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

async def effect_evil(wav_bytes: bytes) -> bytes:
    sr = _get_wav_sample_rate(wav_bytes)
    filter_complex = (
        "[0:a]asplit=2[norm][low];"
        f"[low]asetrate={sr}*0.749,aresample={sr},atempo=1/0.749,adelay=15|15,volume=0.8[low_out];"
        "[norm][low_out]amix=inputs=2:duration=longest:normalize=0[out]"
    )
    return await _run_ffmpeg_filter(wav_bytes, filter_complex)


def accomodate_to_scale(note: float, scale: set[int]) -> float:
    base = np.floor(note)
    candidates = [n for n in range(int(base) - 5, int(base) + 5) if n % 12 in scale]
    return min(candidates, key=lambda n: abs(n - note))

def autotune(wav_bytes: bytes, scale: set[int] = C_MAJOR) -> bytes:
    data, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
    if data.ndim > 1:
        data = np.mean(data, axis=1)

    # Detectamos el pitch
    pitch, flag, _ = librosa.pyin(
        data, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"), sr=sr
    )

    if np.all(np.isnan(pitch)):
        return wav_bytes

    valid_pitch = pitch[~np.isnan(pitch)]
    target_midi = np.array([accomodate_to_scale(librosa.hz_to_midi(f), scale) for f in valid_pitch])
    actual_midi = librosa.hz_to_midi(valid_pitch)

    median_shift = float(np.median(target_midi - actual_midi))

    tuned_data = librosa.effects.pitch_shift(data, sr=sr, n_steps=median_shift)

    buffer = io.BytesIO()
    sf.write(buffer, tuned_data, sr, format="WAV", subtype="PCM_16")

    return buffer.getvalue()

async def effect_autotune(wav_bytes: bytes) -> bytes:
    import asyncio
    return await asyncio.to_thread(autotune, wav_bytes=wav_bytes)
    

EFFECTS: dict[str, AudioEffectFn] = {
    "primordial": effect_primordial,
    "maligno": effect_evil,
    "cantar": effect_autotune
}
