"""Speaker embedding test: compares recordings with each other.

Run (with .venv-agent active):  python test_speaker.py me1.wav me2.wav other.wav
Any format works: wav, m4a, mp3, ogg...
"""

import sys
from itertools import combinations

import av
import numpy as np

from voice_agent import voiceprint
from voice_agent.settings import VOICE_THRESHOLD


def load_audio(path: str) -> np.ndarray:
    """Audio file -> mono 16 kHz int16 samples."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=voiceprint.SAMPLE_RATE)
    parts = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
    for out in resampler.resample(None):
        parts.append(out.to_ndarray().reshape(-1))
    return np.concatenate(parts)


files = sys.argv[1:] or ["me1.wav", "me2.wav", "other.wav"]
print("Loading the model (the first run downloads it, about a minute)...")
voiceprint.load_model()

vectors = {}
for path in files:
    pcm = load_audio(path)
    vectors[path] = voiceprint.embed(pcm)
    print(f"{path}: {len(pcm) / voiceprint.SAMPLE_RATE:.1f} s -> {len(vectors[path])} numbers")

print(f"\nThreshold: {VOICE_THRESHOLD}")
for a, b in combinations(files, 2):
    score = voiceprint.similarity(vectors[a], vectors[b])
    verdict = "same person" if score >= VOICE_THRESHOLD else "different person"
    print(f"{a} ↔ {b}: {score:.2f}  {verdict}")
