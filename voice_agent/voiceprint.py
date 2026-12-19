"""Speaker embedding: the ECAPA model turns a voice into 192 numbers."""

import threading

import numpy as np

from .settings import BASE_DIR, VOICEPRINT

MODEL_SOURCE = "speechbrain/spkrec-ecapa-voxceleb"
MODEL_DIR = BASE_DIR / "models" / "ecapa"
SAMPLE_RATE = 16000

_model = None
_lock = threading.Lock()
_enabled = VOICEPRINT


def enabled() -> bool:
    """Is the voice check on?"""
    return _enabled


def disable() -> None:
    """Turn the voice check off (e.g. the model failed to load); the call goes on."""
    global _enabled
    _enabled = False


def load_model():
    """Load the ECAPA model (about 80 MB is downloaded on the first run, then read from disk)."""
    global _model
    with _lock:
        if _model is None:
            from speechbrain.inference.classifiers import EncoderClassifier
            from speechbrain.utils.fetching import LocalStrategy

            _model = EncoderClassifier.from_hparams(
                source=MODEL_SOURCE,
                savedir=str(MODEL_DIR),
                run_opts={"device": "cpu"},
                local_strategy=LocalStrategy.COPY,
            )
    return _model


def embed(pcm: np.ndarray) -> list[float]:
    """16 kHz int16 audio -> 192 numbers."""
    import torch

    audio = torch.from_numpy(pcm.astype(np.float32) / 32768.0).unsqueeze(0)
    with torch.no_grad():
        vector = load_model().encode_batch(audio)
    return vector.reshape(-1).cpu().numpy().astype(float).tolist()


def similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity: 1 = identical, 0 = unrelated."""
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    norm = np.linalg.norm(x) * np.linalg.norm(y)
    return float(np.clip(x @ y / norm, -1.0, 1.0)) if norm else 0.0
