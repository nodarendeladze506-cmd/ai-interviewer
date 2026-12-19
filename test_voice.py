"""Pitch and loudness of a recording (any format: wav, m4a, mp3...).

Run (with .venv-agent active):  python test_voice.py me1.m4a other.m4a
"""

import sys

import av
import numpy as np
import parselmouth

SAMPLE_RATE = 16000
PITCH_FLOOR = 75
PITCH_CEILING = 400
SPEECH_DB_RANGE = 25


def load_audio(path: str) -> np.ndarray:
    """Audio file -> mono 16 kHz samples in -1..1."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    parts = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
    for out in resampler.resample(None):
        parts.append(out.to_ndarray().reshape(-1))
    return np.concatenate(parts).astype(np.float64) / 32768.0


def analyze(path: str) -> dict:
    """Pitch (Hz) and loudness (dB) of the speech in one recording."""
    sound = parselmouth.Sound(load_audio(path), sampling_frequency=SAMPLE_RATE)
    f0 = sound.to_pitch(pitch_floor=PITCH_FLOOR, pitch_ceiling=PITCH_CEILING).selected_array["frequency"]
    f0 = f0[f0 > 0]
    db = sound.to_intensity().values[0]
    speech = db[db > db.max() - SPEECH_DB_RANGE]
    return {
        "seconds": round(sound.duration, 1),
        "pitch_median": round(float(np.median(f0))) if len(f0) else None,
        "pitch_low": round(float(np.percentile(f0, 5))) if len(f0) else None,
        "pitch_high": round(float(np.percentile(f0, 95))) if len(f0) else None,
        "pitch_std": round(float(np.std(f0))) if len(f0) else None,
        "db_speech": round(float(np.median(speech)), 1),
        "db_max": round(float(db.max()), 1),
    }


for path in sys.argv[1:] or ["test.wav"]:
    print(path, analyze(path))
