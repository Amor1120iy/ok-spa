"""Contract guards for the private ok-script child-session patches.

ok-script 3.0.31 has no public child-session extension points, so these
modules wrap private upstream members.  Every installer must refuse to patch
when the installed version, a required attribute, or a wrapped call signature
no longer matches the pinned contract; these tests pin both the contracts and
the refusal behaviour.
"""
from __future__ import annotations

import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src import ui_patch_guard as guard
from src.child_session_safety import (
    CHILD_SESSION_SAFETY_REQUIREMENTS,
    install_agent_safety,
    install_child_session_safety,
)

CONTRACTS = (
    (
        "child session capture",
        guard.CHILD_SESSION_CAPTURE_REQUIREMENTS,
        guard.CHILD_SESSION_CAPTURE_SIGNATURES,
    ),
    (
        "child session methods",
        guard.CHILD_SESSION_METHODS_REQUIREMENTS,
        guard.CHILD_SESSION_METHODS_SIGNATURES,
    ),
    (
        "child session input safety",
        CHILD_SESSION_SAFETY_REQUIREMENTS,
        guard.CHILD_SESSION_SAFETY_SIGNATURES,
    ),
    (
        "child session agent safety",
        guard.CHILD_SESSION_AGENT_REQUIREMENTS,
        guard.CHILD_SESSION_AGENT_SIGNATURES,
    ),
    (
        "child session interpreter",
        guard.CHILD_SESSION_PYTHON_REQUIREMENTS,
        guard.CHILD_SESSION_PYTHON_SIGNATURES,
    ),
    (
        "child session launcher",
        guard.CHILD_SESSION_LAUNCH_GUARD_REQUIREMENTS,
        guard.CHILD_SESSION_LAUNCH_GUARD_SIGNATURES,
    ),
    (
        "child session game launch",
        guard.CHILD_SESSION_GAME_LAUNCH_REQUIREMENTS,
        guard.CHILD_SESSION_GAME_LAUNCH_SIGNATURES,
    ),
)


def _fake_module(name: str, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


class TestChildSessionContracts(unittest.TestCase):
    def test_installed_ok_script_satisfies_every_child_session_contract(self):
        for feature, requirements, signatures in CONTRACTS:
            with self.subTest(feature=feature):
                result = guard.check_ui_patch(
                    feature, requirements, signatures=signatures
                )
                self.assertTrue(result.ok, result.reason())
                self.assertEqual(result.missing, ())
                self.assertEqual(result.signature_mismatches, ())
                self.assertEqual(result.reason(), "")

    def test_every_checked_signature_belongs_to_a_required_attribute(self):
        for feature, requirements, signatures in CONTRACTS:
            for module_name, members in signatures.items():
                with self.subTest(feature=feature, module=module_name):
                    self.assertIn(module_name, requirements)
                    self.assertLessEqual(set(members), set(requirements[module_name]))

    def test_signature_check_rejects_renamed_removed_and_newly_required_parameters(self):
        class Target:
            def run(self, first, second=2):
                pass

            def added_required(self, first, extra):
                pass

            def renamed(self, other):
                pass

            def shortened(self):
                pass

            def optional_extra(self, first, extra=1):
                pass

            def variadic(self, first, *args, **kwargs):
                pass

            constant = 5

        module = _fake_module("_ok_spa_contract_fake", Target=Target, VALUE=5)
        requirements = {
            "_ok_spa_contract_fake": (
                "Target",
                "Target.run",
                "Target.added_required",
                "Target.renamed",
                "Target.shortened",
                "Target.optional_extra",
                "Target.variadic",
                "VALUE",
            )
        }
        signatures = {
            "_ok_spa_contract_fake": {
                "Target.run": ("self", "first"),
                "Target.added_required": ("self", "first"),
                "Target.renamed": ("self", "first"),
                "Target.shortened": ("self", "first"),
                "Target.optional_extra": ("self", "first"),
                "Target.variadic": ("self", "first", "second"),
                "VALUE": (),
            }
        }
        with patch.dict(sys.modules, {"_ok_spa_contract_fake": module}):
            result = guard.check_ui_patch(
                "fake",
                requirements,
                version=guard.SUPPORTED_OK_SCRIPT_VERSION,
                signatures=signatures,
            )
        self.assertFalse(result.ok)
        self.assertTrue(result.version_matches)
        self.assertEqual(result.missing, ())
        problems = " | ".join(result.signature_mismatches)
        self.assertIn("Target.added_required", problems)
        self.assertIn("requires extra parameter 'extra'", problems)
        self.assertIn("Target.renamed", problems)
        self.assertIn("parameter 1 is 'other', expected 'first'", problems)
        self.assertIn("Target.shortened", problems)
        self.assertIn("no longer accepts positional parameter 'first'", problems)
        self.assertIn("VALUE is not callable", problems)
        self.assertNotIn("Target.run ", problems)
        self.assertNotIn("Target.optional_extra", problems)
        self.assertNotIn("Target.variadic", problems)
        self.assertEqual(len(result.signature_mismatches), 4)
        self.assertIn("upstream call signature changed:", result.reason())

    def test_version_mismatch_skips_without_importing_upstream(self):
        result = guard.check_ui_patch(
            "fake",
            {"_ok_spa_module_that_does_not_exist": ("Thing",)},
            version="0.0.0",
            signatures={"_ok_spa_module_that_does_not_exist": {"Thing": ()}},
        )
        self.assertFalse(result.ok)
        self.assertFalse(result.version_matches)
        self.assertEqual(result.missing, ())
        self.assertEqual(result.signature_mismatches, ())
        self.assertIn("does not match supported", result.reason())

    def _exercise_all_installers(self):
        """Call every installer with fakes and return what it must leave alone."""
        from src import child_session_capture, child_session_launch
        from src import child_session_launch_guard, child_session_methods
        from src import child_session_python, child_session_safety
        from ok.child_session import host, launcher
        from ok.core.start_controller import StartController

        class FakeCapture:
            def __init__(self, client, window, exit_event):
                pass

            def do_get_frame(self):
                return None

            def close(self):
                pass

        class FakeTab:
            def __init__(self, config, device_manager, parent=None):
                pass

            def _apply_status(self, status):
                pass

            def enable_child_sessions(self):
                pass

            def _on_login_complete(self):
                pass

            def stop_session(self):
                pass

        class FakeManager:
            def close(self):
                pass

        coordinator = Mock()
        before = {
            "capture": (
                FakeCapture.__init__,
                FakeCapture.do_get_frame,
                FakeCapture.close,
            ),
            "tab": (
                FakeTab.__init__,
                FakeTab._apply_status,
                FakeTab.enable_child_sessions,
                FakeTab._on_login_complete,
                FakeTab.stop_session,
            ),
            "manager": FakeManager.close,
            "pythonw": host._pythonw,
            "launcher": launcher.launch_agent_in_session,
            "host_script": host.agent_script,
            "start_child_session": StartController._start_child_session,
            "coordinator": child_session_launch._coordinator,
        }
        sentinel = object()
        with (
            patch.object(child_session_launch, "_coordinator", sentinel),
            patch.object(
                child_session_safety, "write_agent_wrapper", side_effect=AssertionError("wrapper written")
            ),
        ):
            before["coordinator"] = sentinel
            results = {
                "capture": child_session_capture.install_child_session_capture(FakeCapture),
                "methods": child_session_methods.install_child_session_methods(
                    tab_module=SimpleNamespace(ChildSessionTab=FakeTab),
                    device_manager_module=SimpleNamespace(DeviceManager=FakeManager),
                ),
                "python": child_session_python.install_child_session_python_patch(),
                "launcher": child_session_launch_guard.install_child_session_launch_guard(),
                "game_launch": child_session_launch.install_child_session_game_launch(
                    controller_class=StartController, coordinator=coordinator
                ),
                "safety": child_session_safety.install_child_session_safety(),
                "agent": child_session_safety.install_agent_safety("wrapper.py"),
            }
            after = {
                "capture": (
                    FakeCapture.__init__,
                    FakeCapture.do_get_frame,
                    FakeCapture.close,
                ),
                "tab": (
                    FakeTab.__init__,
                    FakeTab._apply_status,
                    FakeTab.enable_child_sessions,
                    FakeTab._on_login_complete,
                    FakeTab.stop_session,
                ),
                "manager": FakeManager.close,
                "pythonw": host._pythonw,
                "launcher": launcher.launch_agent_in_session,
                "host_script": host.agent_script,
                "start_child_session": StartController._start_child_session,
                "coordinator": child_session_launch._coordinator,
            }
        self.assertEqual(before, after)
        self.assertIs(after["coordinator"], sentinel)
        self.assertFalse(results["capture"])
        self.assertFalse(results["methods"])
        self.assertFalse(results["python"])
        self.assertFalse(results["launcher"])
        self.assertIsNone(results["game_launch"])
        self.assertFalse(results["safety"])
        self.assertFalse(results["agent"])
        coordinator.start.assert_not_called()

    def test_version_mismatch_refuses_every_child_session_installer(self):
        with (
            patch.object(guard, "installed_ok_script_version", return_value="0.0.0"),
            patch.object(guard.logger, "error") as logged,
        ):
            self._exercise_all_installers()
        self.assertGreaterEqual(logged.call_count, 7)
        messages = "\n".join(str(call.args[0]) for call in logged.call_args_list)
        self.assertIn("installed ok-script 0.0.0 does not match supported", messages)

    def test_signature_mismatch_refuses_every_child_session_installer(self):
        failing = guard.UiPatchCheck(
            "child session",
            guard.SUPPORTED_OK_SCRIPT_VERSION,
            guard.SUPPORTED_OK_SCRIPT_VERSION,
            signature_mismatches=("ok.child_session.host._pythonw parameter 0 is 'x', expected 'self'",),
        )
        with (
            patch.object(guard, "check_ui_patch", return_value=failing),
            patch.object(guard.logger, "error") as logged,
        ):
            self._exercise_all_installers()
        self.assertGreaterEqual(logged.call_count, 7)
        messages = "\n".join(str(call.args[0]) for call in logged.call_args_list)
        self.assertIn("upstream call signature changed:", messages)


if __name__ == "__main__":
    unittest.main()
