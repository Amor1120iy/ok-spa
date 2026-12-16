"""Offline-friendly audio warning detector (shadow mode building block).

The detector looks for the short high-frequency "yellow warning" cue in
recorded combat audio.  It deliberately uses only NumPy: capture runs in a
background thread and every 0.2 s window is scored against a small bank of
validated cue templates.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

SAMPLE_RATE = 48000
WINDOW_SAMPLES = 9600  # 0.2 s
FILTER_ORDER = 4
HIGHPASS_HZ = 1000.0
DEFAULT_STEP_SAMPLES = 150  # 3.125 ms grid; keeps phase error tiny for tones
DEFAULT_HOP_SAMPLES = 1200  # 25 ms between scored buffers
FFT_SIZE = 32768  # linear correlation of a 0.2 s mirror window + one hop
DEFAULT_COOLDOWN_S = 0.6
DEFAULT_TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent / "assets" / "audio" / "yellow_warning_templates.npz"
)


def highpass_array(samples: Iterable[float]) -> np.ndarray:
    """Zero-phase 4th-order high-pass used for templates and search buffers."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if x.size < 2:
        return np.zeros_like(x)
    if not np.all(np.isfinite(x)):
        raise ValueError("audio contains non-finite samples")
    # Reflect padding avoids a discontinuity at the window edges of the FFT.
    pad = min(WINDOW_SAMPLES // 4, x.size - 1)
    xp = np.pad(x, (pad, pad), mode="reflect")
    freqs = np.fft.rfftfreq(xp.size, d=1.0 / SAMPLE_RATE)
    ratio = (freqs / HIGHPASS_HZ) ** (2 * FILTER_ORDER)
    gain = ratio / (1.0 + ratio)
    y = np.fft.irfft(np.fft.rfft(xp) * gain, n=xp.size)[pad : pad + x.size]
    return np.ascontiguousarray(y, dtype=np.float32)


def normalize_window(samples: Iterable[float]) -> Optional[np.ndarray]:
    """De-mean and unit-RMS normalize an already high-passed window."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    x = x - float(x.mean())
    energy = float(np.sqrt(np.mean(x * x)))
    if not np.isfinite(energy) or energy < 1e-5:
        return None
    return np.ascontiguousarray(x / energy, dtype=np.float32)


def prepare_window(samples: Iterable[float]) -> Optional[np.ndarray]:
    """High-pass, de-mean and unit-normalize one 0.2 s / 48 kHz window."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if x.size != WINDOW_SAMPLES:
        raise ValueError(f"expected {WINDOW_SAMPLES} samples, got {x.size}")
    if not np.all(np.isfinite(x)):
        return None
    return normalize_window(highpass_array(x))


class AudioWarningMatcher:
    """Template bank + normalized correlation score for one window."""

    def __init__(self, templates: np.ndarray):
        arr = np.asarray(templates, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr[None, :]
        if arr.ndim != 2 or arr.shape[1] != WINDOW_SAMPLES or arr.shape[0] == 0:
            raise ValueError(
                f"templates must have shape (N, {WINDOW_SAMPLES}), got {arr.shape}"
            )
        if not np.all(np.isfinite(arr)):
            raise ValueError("templates contain non-finite values")
        centered = arr - arr.mean(axis=1, keepdims=True)
        norms = np.sqrt(np.mean(centered * centered, axis=1, keepdims=True))
        if np.any(norms < 1e-5):
            raise ValueError("a template is silent")
        self.templates = np.ascontiguousarray(centered / norms, dtype=np.float32)
        self._spectra = np.conj(np.fft.rfft(self.templates, n=FFT_SIZE, axis=1))

    @classmethod
    def load(cls, path: str | Path = DEFAULT_TEMPLATE_PATH) -> "AudioWarningMatcher":
        with np.load(Path(path), allow_pickle=False) as data:
            return cls(data["templates"])

    @property
    def template_count(self) -> int:
        return int(self.templates.shape[0])

    def score(self, samples: Iterable[float]) -> float:
        window = prepare_window(samples)
        if window is None:
            return 0.0
        # Both operands are zero-mean/unit-RMS, so dot/N is Pearson correlation.
        scores = (self.templates @ window) / WINDOW_SAMPLES
        return float(np.max(scores))

    def score_buffer(self, samples: Iterable[float]) -> tuple[float, int]:
        """Best shift-tolerant match inside a long buffer.

        Returns ``(score, lag)`` where ``lag`` is the first valid sample of the
        0.2 s candidate window inside ``samples``.  A buffer of 48000 Hz
        samples may be up to ``FFT_SIZE - WINDOW_SAMPLES + 1`` long.
        """
        raw = np.asarray(samples, dtype=np.float32).reshape(-1)
        if raw.size < WINDOW_SAMPLES:
            raise ValueError("buffer shorter than one detection window")
        if raw.size + WINDOW_SAMPLES - 1 > FFT_SIZE:
            raise ValueError("buffer too long for the configured FFT size")
        if not np.all(np.isfinite(raw)):
            return 0.0, 0
        x = highpass_array(raw)
        spectrum = np.fft.rfft(x, n=FFT_SIZE)
        corr = np.fft.irfft(spectrum[None, :] * self._spectra, n=FFT_SIZE, axis=1)
        lags = raw.size - WINDOW_SAMPLES + 1
        corr = corr[:, :lags]
        cs = np.concatenate((np.zeros(1), np.cumsum(x.astype(np.float64) ** 2)))
        energy = cs[WINDOW_SAMPLES : WINDOW_SAMPLES + lags] - cs[:lags]
        valid = energy > 1e-7
        if not np.any(valid):
            return 0.0, 0
        denom = np.sqrt(WINDOW_SAMPLES * energy[valid])
        normalized = corr[:, valid] / denom[None, :]
        flat = int(np.argmax(normalized))
        row, col = divmod(flat, normalized.shape[1])
        score = float(np.clip(normalized[row, col], -1.0, 1.0))
        lag = int(np.flatnonzero(valid)[col])
        return score, lag


@dataclass(frozen=True)
class WarningEvent:
    time: float
    score: float


class AudioWarningMonitor:
    """Consume capture chunks, score sliding windows and publish detections.

    ``feed`` is deterministic with respect to the audio stream (cooldown is
    measured in stream time), which also makes it usable for offline replay.
    """

    def __init__(
        self,
        source,
        matcher: AudioWarningMatcher,
        *,
        threshold: float = 0.7,
        cooldown: float = DEFAULT_COOLDOWN_S,
        hop_samples: int = DEFAULT_HOP_SAMPLES,
    ):
        if hop_samples <= 0 or hop_samples > FFT_SIZE - 2 * WINDOW_SAMPLES + 2:
            raise ValueError("hop_samples out of range")
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between 0 and 1")
        self.source = source
        self.matcher = matcher
        self.threshold = threshold
        self.cooldown = cooldown
        self.hop_samples = hop_samples
        self.events: "queue.Queue[WarningEvent]" = queue.Queue(maxsize=64)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._error: Optional[BaseException] = None
        self._buffer = np.zeros(0, dtype=np.float32)
        self._buffer_start = 0
        self._stream_len = 0
        self._buffer_len = WINDOW_SAMPLES + hop_samples - 1
        self._next_eval_end = self._buffer_len
        self._last_event_at = float("-inf")
        self.scored_windows = 0

    @property
    def error(self) -> Optional[BaseException]:
        return self._error

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.is_alive():
            return
        self._stop.clear()
        self._error = None
        self._thread = threading.Thread(target=self._run, name="AudioWarningMonitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        try:
            self.source.stop()
        finally:
            if self._thread is not None:
                self._thread.join(timeout=2.0)
                self._thread = None

    def feed(self, chunk: Iterable[float]) -> list[WarningEvent]:
        samples = np.asarray(chunk, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return []
        if not np.all(np.isfinite(samples)):
            return []
        self._buffer = np.concatenate((self._buffer, samples))
        self._stream_len += samples.size
        found: list[WarningEvent] = []
        while self._stream_len >= self._next_eval_end:
            end = self._next_eval_end
            start = end - self._buffer_len
            rel_start = start - self._buffer_start
            rel_end = end - self._buffer_start
            buffer = self._buffer[rel_start:rel_end]
            score, lag = self.matcher.score_buffer(buffer)
            self.scored_windows += 1
            if score >= self.threshold:
                event_at = (start + lag + WINDOW_SAMPLES) / SAMPLE_RATE
                if event_at - self._last_event_at >= self.cooldown:
                    event = WarningEvent(time=event_at, score=score)
                    self._last_event_at = event_at
                    try:
                        self.events.put_nowait(event)
                    except queue.Full:
                        pass
                    found.append(event)
            self._next_eval_end += self.hop_samples
        keep_from = self._next_eval_end - self._buffer_len
        drop = keep_from - self._buffer_start
        if drop > 0:
            self._buffer = self._buffer[drop:]
            self._buffer_start = keep_from
        return found

    def _run(self) -> None:
        try:
            if not self.source.start():
                raise RuntimeError(f"audio capture failed: {self.source.error}")
            while not self._stop.is_set():
                chunk = self.source.read(timeout=0.1)
                if chunk is None:
                    continue
                self.feed(chunk)
        except Exception as exc:  # capture failure is reported to the task
            self._error = exc
        finally:
            try:
                self.source.stop()
            except Exception:
                pass
