"""Audio helpers: 16 kHz WAV, Opus compression, silent WAV."""

import io
import threading
import wave

import av
import numpy as np
from livekit import rtc
from livekit.agents import utils

from .logs import log_error
from .settings import READ_CHARS_PER_SECOND, STT_SAMPLE_RATE, TTS_SAMPLE_RATE

_resample_lock = threading.Lock()


def to_wav_16k(buffer: utils.AudioBuffer) -> bytes:
    """Mono 16 kHz WAV: about 3 times smaller than 48 kHz. One resampler at a time: the native library is not thread-safe."""
    frame = rtc.combine_audio_frames(buffer)
    if frame.sample_rate == STT_SAMPLE_RATE:
        return frame.to_wav_bytes()
    with _resample_lock:
        resampler = rtc.AudioResampler(frame.sample_rate, STT_SAMPLE_RATE, num_channels=frame.num_channels)
        frames = resampler.push(frame) + resampler.flush()
    return rtc.combine_audio_frames(frames).to_wav_bytes() if frames else frame.to_wav_bytes()


def to_pcm_16k(frame: rtc.AudioFrame) -> np.ndarray:
    """Audio as a 16 kHz int16 array: used for Opus and for the voiceprint."""
    return np.frombuffer(to_wav_16k(frame)[44:], dtype=np.int16)


def to_ogg_opus(frame: rtc.AudioFrame) -> bytes:
    """Mono 16 kHz Opus (24 kbit/s): about 8 times smaller than WAV."""
    pcm = to_pcm_16k(frame)
    out_buf = io.BytesIO()
    with av.open(out_buf, "w", format="ogg") as out:
        stream = out.add_stream("libopus", rate=STT_SAMPLE_RATE)
        stream.codec_context.bit_rate = 24000
        stream.codec_context.layout = "mono"
        audio = av.AudioFrame.from_ndarray(pcm.reshape(1, -1), format="s16", layout="mono")
        audio.sample_rate = STT_SAMPLE_RATE
        for packet in stream.encode(audio):
            out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    return out_buf.getvalue()


def compress_audio(frame: rtc.AudioFrame) -> tuple[bytes, str]:
    """Opus if possible, otherwise WAV; returns (bytes, mime_type)."""
    try:
        return to_ogg_opus(frame), "audio/ogg"
    except Exception as exc:
        log_error("Opus", exc)
        return to_wav_16k(frame), "audio/wav"


def silent_wav(text: str) -> bytes:
    """Silence long enough to read the text: used when Gemini TTS fails."""
    seconds = min(max(len(text) / READ_CHARS_PER_SECOND, 1.0), 15.0)
    pcm = np.zeros(int(seconds * TTS_SAMPLE_RATE), dtype=np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(TTS_SAMPLE_RATE)
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()
