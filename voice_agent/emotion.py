"""Research only: emotion of one answer with the SpeechBrain IEMOCAP model.

Printed in the agent terminal and never saved or sent to the app. Off unless EMOTION_TEST=on in .env.
"""

import threading

import numpy as np

from .settings import BASE_DIR, EMOTION_TEST

MODEL_SOURCE = "speechbrain/emotion-recognition-wav2vec2-IEMOCAP"
MODEL_DIR = BASE_DIR / "models" / "emotion"
NAMES = {"neu": "neutral", "ang": "angry", "hap": "happy", "sad": "sad"}

_model = None
_lock = threading.Lock()
_enabled = EMOTION_TEST


def enabled() -> bool:
    """Is the emotion test on?"""
    return _enabled


def disable() -> None:
    """Turn the emotion test off (e.g. the model failed to load); the call goes on."""
    global _enabled
    _enabled = False


def load_model():
    """Load the emotion model (read from models/emotion; downloaded on the first run)."""
    global _model
    with _lock:
        if _model is None:
            from speechbrain.inference.interfaces import foreign_class
            from speechbrain.utils.fetching import LocalStrategy

            _model = foreign_class(
                source=MODEL_SOURCE,
                pymodule_file="custom_interface.py",
                classname="CustomEncoderWav2vec2Classifier",
                savedir=str(MODEL_DIR),
                run_opts={"device": "cpu"},
                local_strategy=LocalStrategy.COPY,
            )
    return _model


def classify(pcm: np.ndarray) -> dict:
    """16 kHz int16 audio -> percent for each emotion."""
    import torch

    model = load_model()
    wav = torch.from_numpy(pcm.astype(np.float32) / 32768.0).unsqueeze(0)
    with _lock, torch.no_grad():
        probs = model.classify_batch(wav)[0].reshape(-1).numpy().astype(float)
    if probs.max() <= 0:
        probs = np.exp(probs)
    probs = probs / probs.sum()
    labels = model.hparams.label_encoder.ind2lab
    return {NAMES.get(labels[i], labels[i]): round(float(p) * 100) for i, p in enumerate(probs)}
