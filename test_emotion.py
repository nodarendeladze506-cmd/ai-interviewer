"""Research only: speech emotion recognition with a ready SpeechBrain model (never used on candidates).

Model: speechbrain/emotion-recognition-wav2vec2-IEMOCAP, 4 emotions (neutral, angry, happy, sad),
trained on acted English speech. The first run downloads about 380 MB into models/emotion.

Run (with .venv-agent active):  python test_emotion.py calm.m4a happy.m4a angry.m4a sad.m4a
"""

import sys

import av
import numpy as np
import torch

from voice_agent.settings import BASE_DIR

SAMPLE_RATE = 16000
MODEL_SOURCE = "speechbrain/emotion-recognition-wav2vec2-IEMOCAP"
MODEL_DIR = BASE_DIR / "models" / "emotion"
NAMES = {"neu": "neutral", "ang": "angry", "hap": "happy", "sad": "sad"}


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
    return np.concatenate(parts).astype(np.float32) / 32768.0


def load_model():
    """Download (first run) and load the emotion model."""
    from speechbrain.inference.interfaces import foreign_class
    from speechbrain.utils.fetching import LocalStrategy

    return foreign_class(
        source=MODEL_SOURCE,
        pymodule_file="custom_interface.py",
        classname="CustomEncoderWav2vec2Classifier",
        savedir=str(MODEL_DIR),
        run_opts={"device": "cpu"},
        local_strategy=LocalStrategy.COPY,
    )


def classify(model, path: str) -> dict:
    """Probability of each emotion for one recording."""
    wav = torch.from_numpy(load_audio(path)).unsqueeze(0)
    with torch.no_grad():
        probs = model.classify_batch(wav)[0].reshape(-1).numpy().astype(float)
    if probs.max() <= 0:
        probs = np.exp(probs)
    probs = probs / probs.sum()
    labels = model.hparams.label_encoder.ind2lab
    return {NAMES.get(labels[i], labels[i]): round(float(p) * 100) for i, p in enumerate(probs)}


model = load_model()
for path in sys.argv[1:]:
    scores = classify(model, path)
    best = max(scores, key=scores.get)
    print(f"{path}: {best.upper()} {scores}")
