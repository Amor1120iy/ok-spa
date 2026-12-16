"""Independent-frame verification for the opponent's target score.

Adapted from upstream silverpalace-auto ``target_guard.py`` (MIT).  The
module is deliberately pure: callers pass a reader, so the guard can be
tested offline and never captures or clicks by itself.
"""
from __future__ import annotations


def confirmed_target(first, read_again, previous=None, full=None, log=None):
    """Confirm a target score using independent frames when a read looks off.

    ``first`` is the initial cropped OCR value.  ``read_again()`` must perform
    a fresh capture and OCR of the same target box.  ``previous`` is the last
    verified target (from the preceding round when the round changes), and
    ``full`` is the optional full-screen OCR string for the same score.

    The initial read is followed by one fresh confirmation read.  If those
    agree on a normal value it is returned.  A disagreement, low value,
    suspicious change, or disagreement with ``full`` triggers three further
    reads; at least two must agree on a plausible value.  An implausible
    spike above eight times ``previous`` additionally needs ``full`` to match
    its text exactly.  A genuine decline is allowed once independently
    confirmed; no score is ever synthesized.
    """
    second = read_again()
    suspect = (
        first != second
        or not first
        or first < 100
        or (previous and (first < previous or first > 8 * previous))
        or (full and full.isdigit() and int(full) != first)
    )
    if not suspect:
        return first

    reads = [read_again() for _ in range(3)]
    if log:
        log("目标复读", first, second, reads)
    for value in reads:
        if value and value >= 100 and reads.count(value) >= 2:
            # An implausible spike needs independent evidence, not just
            # identical pixels from the same frame.
            if previous and value > 8 * previous and str(value) != full:
                return None
            return value
    return None


__all__ = ["confirmed_target"]
