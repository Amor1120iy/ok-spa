"""Rebuild the yellow-warning audio template bank from labelled recordings.

The input recordings live under ignored screenshots/combat-analysis; only the
small compiled template bank is meant to be committed.
"""
from __future__ import annotations

import argparse
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.audio_warning import DEFAULT_TEMPLATE_PATH, SAMPLE_RATE, WINDOW_SAMPLES
from src.windup_audio import FORMAT

# Window start and observed damage flash (seconds). Reserve hits 4/5 for replay.
TRAINING = [(4.06, 5.30), (10.13, 11.067), (15.90, 16.833)]


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wav:
        if wav.getframerate() != 48000 or wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError(f"{path} must be mono 48 kHz 16-bit PCM")
        raw = wav.readframes(wav.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def build(analysis_root: Path) -> tuple[np.ndarray, list[str]]:
    templates: list[np.ndarray] = []
    sources: list[str] = []
    audio = read_wav(analysis_root / 'yellow_hit' / 'audio.wav')
    for at, impact in TRAINING:
        start = round(at * SAMPLE_RATE)
        end = start + WINDOW_SAMPLES
        if start < 0 or end > audio.size or end / SAMPLE_RATE > impact - 0.5:
            raise ValueError(f'Invalid pre-impact window at {at}s')
        window = audio[start:end]
        if np.std(window) < 1e-5:
            raise ValueError(f'Silent window at {at}s')
        templates.append(window)
        sources.append(f'yellow_hit@{at:.3f}')
    return np.stack(templates).astype(np.float32), sources


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--analysis-root",
        type=Path,
        default=Path("screenshots/combat-analysis/20261216-1318"),
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_TEMPLATE_PATH)
    args = parser.parse_args()
    templates, sources = build(args.analysis_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, format=FORMAT, templates=templates, sources=np.array(sources))
    print(f"wrote {args.output} with {len(sources)} templates, shape={templates.shape}")


if __name__ == "__main__":
    main()
