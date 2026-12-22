"""Classify ok-script 3.0.31 interaction backends by their real classes.

ok-script 3.0.31 exports its concrete interaction backends from
``ok.device.interaction_methods`` (``PynputInteraction``, ``PyDirectInteraction``
and, on Windows, ``PostMessageInteraction``) and keeps its non-Windows
stand-ins compatible with ``isinstance``.  ``ChildSessionInteraction`` is not
re-exported by that package; its defining module
``ok.device.interaction_methods.child_session`` is the import path the
framework's own ``DeviceManager`` uses.

Classifying with ``isinstance`` instead of matching ``(cls.__module__,
cls.__name__)`` strings recognises subclasses and relocated classes through
their real type, while a mock or a test double that merely borrows a class
name is not mistaken for a backend.  Imports are lazy so modules that only
need these helpers do not pull in input backends at import time; an import
failure is reported as "not this backend" so callers fail closed.

Contract guard: ``TestInteractionBackendContract`` in ``tests/TestInputGuard.py``
checks against the installed ok-script that these four classes still exist at
these paths and are subclasses of ``BaseInteraction``.  A future ok-script
upgrade that renames or moves them fails that test first; update this adapter
and its rationale then.
"""
from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=1)
def _backend_classes():
    """Return the pinned ok-script 3.0.31 interaction classes, or None."""
    try:
        from ok.device.interaction_methods import (
            PostMessageInteraction,
            PyDirectInteraction,
            PynputInteraction,
        )
        from ok.device.interaction_methods.child_session import ChildSessionInteraction
    except Exception:
        return None
    return {
        "pynput": PynputInteraction,
        "pydirect": PyDirectInteraction,
        "post_message": PostMessageInteraction,
        "child_session": ChildSessionInteraction,
    }


def _is_backend(interaction, key):
    if interaction is None:
        return False
    classes = _backend_classes()
    if not classes:
        return False
    try:
        return isinstance(interaction, classes[key])
    except Exception:
        return False


def is_foreground_interaction(interaction):
    """Whether ``interaction`` is Pynput or PyDirect, the two foreground backends."""
    return _is_backend(interaction, "pynput") or _is_backend(interaction, "pydirect")


def is_pynput_interaction(interaction):
    """Whether ``interaction`` is the Pynput foreground backend."""
    return _is_backend(interaction, "pynput")


def is_pydirect_interaction(interaction):
    """Whether ``interaction`` is the PyDirect foreground backend."""
    return _is_backend(interaction, "pydirect")


def is_background_interaction(interaction):
    """Whether ``interaction`` is the window-message (PostMessage) backend.

    That backend posts mouse/keyboard messages straight to the game window, so
    it does not need the game to own the OS foreground.
    """
    return _is_backend(interaction, "post_message")


def is_cursor_sync_interaction(interaction):
    """Whether ``interaction`` is ok-spa's cursor-synchronised background backend.

    It subclasses ok-script's ``PostMessageInteraction`` (so it is also a
    background interaction) and adds a real-cursor move around the posted
    click.  Training category tabs accept that click without raising the game
    window; other experimental backends still do not.
    """
    if interaction is None:
        return False
    try:
        from src.compat.ok_script.cursor_sync import CursorSyncBackground
    except Exception:
        return False
    try:
        return isinstance(interaction, CursorSyncBackground)
    except Exception:
        return False


def is_child_session_interaction(interaction):
    """Whether ``interaction`` is the ChildSession backend.

    That backend forwards every mouse/key event to the agent running inside a
    separate Windows session; the host's cursor, keyboard state and window
    handles are irrelevant to it.
    """
    return _is_backend(interaction, "child_session")
