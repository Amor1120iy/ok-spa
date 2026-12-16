"""Phase-independent matching of pre-impact spectral changes at 48 kHz."""
from pathlib import Path

import numpy as np

from src.audio_warning import DEFAULT_TEMPLATE_PATH, WINDOW_SAMPLES

STEP = 240  # 5 ms
FRAME = 960  # 20 ms
HANN = np.hanning(FRAME).astype(np.float32)
FORMAT = 'yellow-windup-v2'


def fingerprints(raw):
    frames = np.lib.stride_tricks.sliding_window_view(raw, FRAME)[::STEP]
    spectrum = np.abs(np.fft.rfft(frames * HANN, axis=1)[:, 20:300])
    bands = np.log(0.01 + spectrum.reshape(len(frames), 70, 4).sum(axis=2))
    # 13 observations spaced 15 ms apart; remove stationary background per band.
    count = 1 + (WINDOW_SAMPLES - FRAME) // STEP
    windows = np.lib.stride_tricks.sliding_window_view(bands, count, axis=0)[:, :, ::3]
    changes = (windows - windows.mean(axis=2, keepdims=True)).reshape(len(windows), -1)
    return changes / np.maximum(np.linalg.norm(changes, axis=1, keepdims=True), 1e-5)


class WindupMatcher:
    def __init__(self, templates):
        self.features = np.stack([fingerprints(row)[0] for row in templates])

    @classmethod
    def load(cls, path: Path = DEFAULT_TEMPLATE_PATH):
        with np.load(path, allow_pickle=False) as bank:
            if 'format' not in bank or bank['format'].item() != FORMAT:
                raise ValueError('Expected a pre-impact template bank; rebuild legacy assets')
            raw = bank['templates']
            if raw.shape != (3, WINDOW_SAMPLES) or not np.isfinite(raw).all():
                raise ValueError('Invalid windup templates')
            return cls(raw)

    def score_buffer(self, samples):
        raw = np.asarray(samples, dtype=np.float32)
        if len(raw) < WINDOW_SAMPLES or not np.isfinite(raw).all() or np.max(np.abs(raw)) < 1e-5:
            return 0.0, 0
        scores = (fingerprints(raw) @ self.features.T).max(axis=1)
        best = int(scores.argmax())
        return float(np.clip(scores[best], 0, 1)), best * STEP
