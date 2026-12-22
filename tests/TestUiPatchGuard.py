"""Tests for the runtime contract guarding ok-script UI monkey patches."""
from __future__ import annotations

import importlib
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import tomllib
import types
import unittest
from unittest.mock import patch

from src import ui_patch_guard as guard


ROOT = Path(__file__).resolve().parents[1]

# Every requirement set defined in ``ui_patch_guard`` must be exercised below
# against the real installed ok-script, so a new patch entry point cannot be
# added without joining the version/contract check.
CONTRACT_CASES = (
    ("task/settings UI polish", "UI_POLISH_REQUIREMENTS", None),
    ("template groups UI", "TEMPLATE_GROUPS_REQUIREMENTS", "TEMPLATE_GROUPS_SIGNATURES"),
    ("update-source controls", "UPDATE_SOURCE_UI_REQUIREMENTS", None),
    ("GitHub Mirror update field", "UPDATE_MIRROR_UI_REQUIREMENTS", None),
    ("About changelog", "UPDATE_CHANGELOG_UI_REQUIREMENTS", None),
    ("run bar launch stage", "RUN_BAR_PHASE_REQUIREMENTS", "RUN_BAR_PHASE_SIGNATURES"),
    ("child session methods", "CHILD_SESSION_METHODS_REQUIREMENTS", "CHILD_SESSION_METHODS_SIGNATURES"),
    ("child task startup", "CHILD_START_REQUIREMENTS", None),
    ("child session capture", "CHILD_SESSION_CAPTURE_REQUIREMENTS", "CHILD_SESSION_CAPTURE_SIGNATURES"),
    ("child session window", "CHILD_SESSION_WINDOW_REQUIREMENTS", "CHILD_SESSION_WINDOW_SIGNATURES"),
    ("child session agent", "CHILD_SESSION_AGENT_REQUIREMENTS", "CHILD_SESSION_AGENT_SIGNATURES"),
    ("child session safety", "CHILD_SESSION_AGENT_REQUIREMENTS", "CHILD_SESSION_SAFETY_SIGNATURES"),
    ("child session python", "CHILD_SESSION_PYTHON_REQUIREMENTS", "CHILD_SESSION_PYTHON_SIGNATURES"),
    ("child session launch guard", "CHILD_SESSION_LAUNCH_GUARD_REQUIREMENTS", "CHILD_SESSION_LAUNCH_GUARD_SIGNATURES"),
    ("child session game launch", "CHILD_SESSION_GAME_LAUNCH_REQUIREMENTS", "CHILD_SESSION_GAME_LAUNCH_SIGNATURES"),
    ("default window appearance", "APPEARANCE_DEFAULTS_REQUIREMENTS", None),
    ("native acrylic window material", "WINDOW_MATERIAL_REQUIREMENTS", "WINDOW_MATERIAL_SIGNATURES"),
    ("screenshot privacy masking", "SCREENSHOT_PRIVACY_REQUIREMENTS", "SCREENSHOT_PRIVACY_SIGNATURES"),
    ("error screenshot preservation", "ERROR_SCREENSHOTS_REQUIREMENTS", "ERROR_SCREENSHOTS_SIGNATURES"),
)


class TestUiPatchGuard(unittest.TestCase):
    def test_supported_version_matches_project_pins(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        qt_deps = project["project"]["optional-dependencies"]["qt"]
        pinned = next(dep for dep in qt_deps if dep.startswith("ok-script["))
        self.assertEqual(pinned.split("==", 1)[1], guard.SUPPORTED_OK_SCRIPT_VERSION)

        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn(f"ok-script[adb,default,ocr,qt]=={guard.SUPPORTED_OK_SCRIPT_VERSION}", requirements)

    def test_all_contracts_match_the_installed_upstream(self):
        for feature, requirements_name, signatures_name in CONTRACT_CASES:
            with self.subTest(feature=feature):
                result = guard.check_ui_patch(
                    feature,
                    getattr(guard, requirements_name),
                    signatures=getattr(guard, signatures_name) if signatures_name else None,
                )
                self.assertTrue(result.ok, result.reason())
                self.assertEqual(result.missing, ())
                self.assertEqual(result.signature_mismatches, ())
                self.assertEqual(result.reason(), "")

    def test_unified_contract_list_covers_every_requirement_set(self):
        declared = {
            name
            for name in dir(guard)
            if name.endswith("_REQUIREMENTS") and isinstance(getattr(guard, name), dict)
        }
        covered = {requirements_name for _, requirements_name, _ in CONTRACT_CASES}
        self.assertEqual(declared - covered, set())
        declared_signatures = {
            name
            for name in dir(guard)
            if name.endswith("_SIGNATURES") and isinstance(getattr(guard, name), dict)
        }
        covered_signatures = {
            signatures_name for _, _, signatures_name in CONTRACT_CASES if signatures_name
        }
        self.assertEqual(declared_signatures - covered_signatures, set())

    def test_version_mismatch_rejects_before_importing_upstream(self):
        # ``None`` in sys.modules makes importlib raise if the guard tries to
        # import the contract module despite the version mismatch.
        with patch.dict(sys.modules, {"not_a_real_ui_module": None}):
            result = guard.check_ui_patch(
                "feature",
                {"not_a_real_ui_module": ("Thing",)},
                version="0.0.0",
            )
        self.assertFalse(result.version_matches)
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ())
        self.assertIn("0.0.0", result.reason())
        self.assertIn(guard.SUPPORTED_OK_SCRIPT_VERSION, result.reason())

    def test_missing_upstream_attribute_is_reported(self):
        module = types.ModuleType("_ui_patch_contract_fake")
        module.Thing = type("Thing", (), {"run": lambda self: None})
        with patch.dict(sys.modules, {module.__name__: module}):
            result = guard.check_ui_patch(
                "feature",
                {module.__name__: ("Thing", "Thing.run", "Thing.missing")},
                version=guard.SUPPORTED_OK_SCRIPT_VERSION,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ("_ui_patch_contract_fake.Thing.missing",))
        self.assertIn("Thing.missing", result.reason())

    def test_incompatible_signature_is_reported(self):
        module = types.ModuleType("_ui_patch_signature_fake")
        module.Thing = type("Thing", (), {"run": lambda self, changed=None: None})
        with patch.dict(sys.modules, {module.__name__: module}):
            result = guard.check_ui_patch(
                "feature",
                {module.__name__: ("Thing", "Thing.run")},
                signatures={module.__name__: {"Thing.run": ("self", "event")}},
                version=guard.SUPPORTED_OK_SCRIPT_VERSION,
            )
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ())
        self.assertEqual(len(result.signature_mismatches), 1)
        self.assertIn("_ui_patch_signature_fake.Thing.run", result.signature_mismatches[0])
        self.assertIn("'changed'", result.signature_mismatches[0])
        self.assertIn("Thing.run", result.reason())

    def test_guard_logs_reason_when_rejecting(self):
        with patch.object(guard, "installed_ok_script_version", return_value="0.0.0"), \
                patch.object(guard.logger, "error") as log:
            allowed = guard.guard_ui_patch("sample feature", {})
        self.assertFalse(allowed)
        log.assert_called_once()
        message = log.call_args.args[0]
        self.assertIn("sample feature", message)
        self.assertIn("0.0.0", message)
        self.assertIn(guard.SUPPORTED_OK_SCRIPT_VERSION, message)

    def test_installers_leave_every_upstream_ui_untouched_on_version_mismatch(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONIOENCODING"] = "utf-8"
        script = r'''
            from unittest.mock import patch
            from PySide6.QtWidgets import QApplication
            QApplication.instance() or QApplication([])

            import ok.ui.qt.tasks.tasks_page as tasks_page
            import ok.ui.qt.tasks.TemplateTab as template_tab
            import ok.ui.qt.settings.config_section as config_section
            import ok.ui.qt.settings.settings_page as settings_page
            import ok.ui.qt.settings.GlobalConfigTab as global_config_tab
            import ok.ui.qt.tasks.config_editors as config_editors
            import ok.ui.qt.about.MirrorChyan as mirror_chyan
            import ok.ui.qt.about.AboutTab as about_tab
            import ok.ui.qt.about.UpdateCard as update_card
            import ok.ui.qt.shell.run_bar as run_bar
            import ok.ui.qt.child_session.child_session_tab as child_session_tab
            import ok.device.DeviceManager as device_manager
            import ok.ui.qt.common.config as ui_config
            import ok.ui.qt.kit.window as kit_window
            import ok.core.screenshot as screenshot_module
            import ok.notification.manager as notification_manager
            import ok.task.TaskExecutor as executor_module

            import src.ui_patch_guard as guard
            import src.ui_polish as ui_polish
            import src.template_groups_ui as template_groups_ui
            import src.update_source_ui as update_source_ui
            import src.update_mirror as update_mirror
            import src.update_changelog_ui as update_changelog_ui
            import src.run_bar_phase as run_bar_phase
            import src.child_session_methods as child_session_methods
            import src.window_material as window_material
            import src.screenshot_privacy as screenshot_privacy
            import src.error_screenshots as error_screenshots

            snapshot = {
                "TaskIconTile": tasks_page.TaskIconTile,
                "TaskRow": tasks_page.TaskRow,
                "TaskDetail": tasks_page.TaskDetail,
                "TasksPage": tasks_page.TasksPage,
                "ROW_HEIGHT": tasks_page.ROW_HEIGHT,
                "TRIGGER_LIST_MAX_HEIGHT": tasks_page.TRIGGER_LIST_MAX_HEIGHT,
                "ConfigSection": config_section.ConfigSection,
                "settings.ConfigSection": settings_page.ConfigSection,
                "SettingsPage": settings_page.SettingsPage,
                "GlobalConfigTab": global_config_tab.GlobalConfigTab,
                "LineEditEditor": config_editors.LineEditEditor,
                "TemplateTab": template_tab.TemplateTab,
                "show_source_hint": mirror_chyan.MirrorChyanCard._show_source_hint,
                "should_choose_source": mirror_chyan.should_choose_source,
                "AboutTab.__init__": about_tab.AboutTab.__init__,
                "about.should_choose_source": about_tab.should_choose_source,
                "UpdateCard.__init__": update_card.UpdateCard.__init__,
                "ChangeLogView": update_card.ChangeLogView,
                "about.ChangeLogView": about_tab.ChangeLogView,
                "RunBar.refresh": run_bar.RunBar.refresh,
                "ChildSessionTab.enable_child_sessions": child_session_tab.ChildSessionTab.enable_child_sessions,
                "ChildSessionTab._on_login_complete": child_session_tab.ChildSessionTab._on_login_complete,
                "ChildSessionTab.stop_session": child_session_tab.ChildSessionTab.stop_session,
                "DeviceManager.close": device_manager.DeviceManager.close,
                "DEFAULT_BACKDROP": ui_config.DEFAULT_BACKDROP,
                "cfg.theme_mode": ui_config.cfg.theme_mode,
                "cfg.backdrop": ui_config.cfg.backdrop,
                "KitWindow._draws_mica": kit_window.KitWindow._draws_mica,
                "ContentLayer.paintEvent": kit_window.ContentLayer.paintEvent,
                "Screenshot.to_pil_image": screenshot_module.Screenshot.to_pil_image,
                "Screenshot.add_task": screenshot_module.Screenshot.add_task,
                "Screenshot._cleanup_folders": screenshot_module.Screenshot._cleanup_folders,
                "NotificationManager._send": notification_manager.NotificationManager._send,
                "error_screenshot_name": executor_module.error_screenshot_name,
            }
            with patch.object(guard, "installed_ok_script_version", return_value="0.0.0"), \
                    patch.object(guard.logger, "error") as log:
                assert ui_polish.install_ui_polish() is None
                assert template_groups_ui.install_template_groups() is None
                assert update_source_ui.install_update_source_ui() is False
                assert update_mirror.install_update_mirror_ui() is False
                assert update_changelog_ui.install_update_changelog_ui() is False
                assert run_bar_phase.install_run_bar_phase() is None
                assert child_session_methods.install_child_session_methods() is False
                assert window_material.install_default_appearance() is False
                assert window_material.install_native_acrylic() is False
                assert screenshot_privacy.install_screenshot_privacy(None) is False
                assert error_screenshots.install_error_screenshots() is False
            bad_material = {"ok.ui.qt.kit.window": {"KitWindow._draws_mica": ("self", "extra")}}
            bad_privacy = {"ok.core.screenshot": {"Screenshot.to_pil_image": ("self", "renamed")}}
            bad_error = {
                "ok.core.screenshot": {"Screenshot.add_task": ("self", "renamed")},
                "ok.task.TaskExecutor": {"error_screenshot_name": ("task", "error")},
            }
            with patch.object(guard, "WINDOW_MATERIAL_SIGNATURES", bad_material), \
                    patch.object(guard, "SCREENSHOT_PRIVACY_SIGNATURES", bad_privacy), \
                    patch.object(guard, "ERROR_SCREENSHOTS_SIGNATURES", bad_error), \
                    patch.object(guard.logger, "error") as signature_log:
                assert window_material.install_native_acrylic() is False
                assert screenshot_privacy.install_screenshot_privacy(None) is False
                assert error_screenshots.install_error_screenshots() is False
            assert signature_log.call_count == 3
            current = {
                "TaskIconTile": tasks_page.TaskIconTile,
                "TaskRow": tasks_page.TaskRow,
                "TaskDetail": tasks_page.TaskDetail,
                "TasksPage": tasks_page.TasksPage,
                "ROW_HEIGHT": tasks_page.ROW_HEIGHT,
                "TRIGGER_LIST_MAX_HEIGHT": tasks_page.TRIGGER_LIST_MAX_HEIGHT,
                "ConfigSection": config_section.ConfigSection,
                "settings.ConfigSection": settings_page.ConfigSection,
                "SettingsPage": settings_page.SettingsPage,
                "GlobalConfigTab": global_config_tab.GlobalConfigTab,
                "LineEditEditor": config_editors.LineEditEditor,
                "TemplateTab": template_tab.TemplateTab,
                "show_source_hint": mirror_chyan.MirrorChyanCard._show_source_hint,
                "should_choose_source": mirror_chyan.should_choose_source,
                "AboutTab.__init__": about_tab.AboutTab.__init__,
                "about.should_choose_source": about_tab.should_choose_source,
                "UpdateCard.__init__": update_card.UpdateCard.__init__,
                "ChangeLogView": update_card.ChangeLogView,
                "about.ChangeLogView": about_tab.ChangeLogView,
                "RunBar.refresh": run_bar.RunBar.refresh,
                "ChildSessionTab.enable_child_sessions": child_session_tab.ChildSessionTab.enable_child_sessions,
                "ChildSessionTab._on_login_complete": child_session_tab.ChildSessionTab._on_login_complete,
                "ChildSessionTab.stop_session": child_session_tab.ChildSessionTab.stop_session,
                "DeviceManager.close": device_manager.DeviceManager.close,
                "DEFAULT_BACKDROP": ui_config.DEFAULT_BACKDROP,
                "cfg.theme_mode": ui_config.cfg.theme_mode,
                "cfg.backdrop": ui_config.cfg.backdrop,
                "KitWindow._draws_mica": kit_window.KitWindow._draws_mica,
                "ContentLayer.paintEvent": kit_window.ContentLayer.paintEvent,
                "Screenshot.to_pil_image": screenshot_module.Screenshot.to_pil_image,
                "Screenshot.add_task": screenshot_module.Screenshot.add_task,
                "Screenshot._cleanup_folders": screenshot_module.Screenshot._cleanup_folders,
                "NotificationManager._send": notification_manager.NotificationManager._send,
                "error_screenshot_name": executor_module.error_screenshot_name,
            }
            assert current == snapshot
            assert log.call_count == 11
            print("UI_PATCH_GUARD_SKIP_OK")
        '''
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(script)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + "\n" + result.stderr)
        self.assertIn("UI_PATCH_GUARD_SKIP_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
