"""Prosody: pitch (Hz) and loudness (dB) of one answer. Technical metrics only, never part of the score."""

import numpy as np

SAMPLE_RATE = 16000
PITCH_FLOOR = 75
PITCH_CEILING = 400
SPEECH_DB_RANGE = 25


def analyze(pcm: np.ndarray) -> dict:
    """16 kHz int16 audio -> median pitch and speech loudness (None when it cannot be measured)."""
    import parselmouth

    sound = parselmouth.Sound(pcm.astype(np.float64) / 32768.0, sampling_frequency=SAMPLE_RATE)
    f0 = sound.to_pitch(pitch_floor=PITCH_FLOOR, pitch_ceiling=PITCH_CEILING).selected_array["frequency"]
    f0 = f0[f0 > 0]
    db = sound.to_intensity().values[0]
    db = db[np.isfinite(db) & (db > 0)]
    speech = db[db > db.max() - SPEECH_DB_RANGE] if len(db) else db
    return {
        "pitch": round(float(np.median(f0)), 1) if len(f0) else None,
        "db": round(float(np.median(speech)), 1) if len(speech) else None,
    }
