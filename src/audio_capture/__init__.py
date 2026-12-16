"""Windows process-loopback audio capture, adapted from ok-nte (GPL-3.0).

Only the capture plumbing is reused here. The warning matcher lives in
``src.audio_warning`` and does not depend on ok-nte's sound-combat task.
"""
from src.audio_capture.base import CAPTURE_SAMPLE_RATE, AudioCaptureSource
from src.audio_capture.process_loopback import ProcessLoopbackSource

__all__ = ["CAPTURE_SAMPLE_RATE", "AudioCaptureSource", "ProcessLoopbackSource"]
