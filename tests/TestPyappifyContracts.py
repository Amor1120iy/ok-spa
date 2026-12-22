import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src import pyappify_contract as pc

ROOT = Path(__file__).resolve().parents[1]


def _resolver(modules):
    def resolve(name):
        if name in modules:
            return modules[name]
        raise ImportError(name)

    return resolve


SIMPLE_CONTRACT = {
    "signatures": {
        "fake.members.run": "(value, flag=True)",
    },
    "attributes": ("fake.members.VALUE",),
    "constants": {
        "fake.members.MODE": "a",
        "fake.members.ERRORS": {1: "one", 2: "two"},
    },
}


class TestInstalledPyappifyContract(unittest.TestCase):
    def test_installed_pyappify_matches_the_pinned_version(self):
        self.assertEqual(pc.installed_pyappify_version(), pc.EXPECTED_PYAPPIFY_VERSION)
        self.assertEqual(pc.EXPECTED_PYAPPIFY_VERSION, "1.0.30")

    def test_every_installed_contract_is_satisfied(self):
        self.assertEqual(pc.update_mirror_contract_issues(), [])
        self.assertEqual(pc.update_versions_contract_issues(), [])
        self.assertEqual(pc.dev_update_source_contract_issues(), [])

    def test_mirror_contract_covers_every_replaced_or_consumed_member(self):
        signatures = pc.MIRROR_CONTRACT["signatures"]
        self.assertIn("pyappify.package_update._open", signatures)
        self.assertIn("pyappify.package_range.RemoteFile._open", signatures)
        self.assertIn("pyappify.package_update._ordered_sources", signatures)
        self.assertIn("pyappify.package_update._cdk", signatures)
        constants = pc.MIRROR_CONTRACT["constants"]
        self.assertEqual(constants["pyappify.package_update.SOURCE_GITHUB"], "github")
        self.assertEqual(constants["pyappify.package_update.SOURCE_MIRRORCHYAN"], "mirrorchyan")

    def test_versions_contract_covers_every_replaced_or_consumed_member(self):
        signatures = pc.VERSIONS_CONTRACT["signatures"]
        self.assertIn("pyappify.versions.is_greater_version", signatures)
        self.assertIn("pyappify.versions.sort_version_tags", signatures)
        self.assertIn("pyappify.versions.version_tag_key", signatures)
        self.assertIn("pyappify.package_update._relation", signatures)
        self.assertIn("pyappify.package_update._entries", signatures)
        attributes = pc.VERSIONS_CONTRACT["attributes"]
        self.assertIn("pyappify.is_greater_version", attributes)
        self.assertIn("pyappify.package_update.is_greater_version", attributes)
        self.assertIn("pyappify.package_update.sort_version_tags", attributes)

    def test_dev_source_contract_covers_every_replaced_or_consumed_member(self):
        signatures = pc.DEV_SOURCE_CONTRACT["signatures"]
        for name in (
            "get_update_sources", "set_update_source", "set_mirrorchyan_cdk",
            "set_mirrorchyan_rid", "check_mirrorchyan_cdk", "get_version_list",
        ):
            self.assertIn(f"pyappify.{name}", signatures)
        for name in (
            "pyappify.package_update._mirrorchyan_query",
            "pyappify.package_update._note_lines",
            "pyappify.package_update._entries",
            "pyappify.package_update._process._raise_if_exit_requested",
            "ok.ui.qt.about.MirrorChyan.setup_mirrorchyan",
            "ok.ui.qt.about.AboutTab.AboutTab.__init__",
        ):
            self.assertIn(name, signatures)
        attributes = pc.DEV_SOURCE_CONTRACT["attributes"]
        self.assertIn("ok.ui.qt.about.MirrorChyan.MirrorChyanCard", attributes)
        self.assertIn("ok.ui.qt.about.MirrorChyan._REQUIRED_API", attributes)
        self.assertIn("ok.ui.qt.about.AboutTab.setup_mirrorchyan", attributes)
        constants = pc.DEV_SOURCE_CONTRACT["constants"]
        self.assertIn("pyappify.package_update.MIRRORCHYAN_ERRORS", constants)
        self.assertIn("pyappify.package_update.MIRRORCHYAN_CDK_ERRORS", constants)


class TestContractIssues(unittest.TestCase):
    def _modules(self, **overrides):
        run = lambda value, flag=True: None
        values = {
            "run": run,
            "VALUE": 1,
            "MODE": "a",
            "ERRORS": {1: "one", 2: "two"},
        }
        values.update(overrides)
        return {"fake.members": SimpleNamespace(**values)}

    def test_matching_fake_passes(self):
        issues = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30", resolver=_resolver(self._modules()))
        self.assertEqual(issues, [])

    def test_version_mismatch_is_reported_alone_without_resolving(self):
        def boom(name):
            raise AssertionError("members must not be resolved after a version mismatch")

        issues = pc.pyappify_contract_issues(SIMPLE_CONTRACT, version="1.0.31", resolver=boom)
        self.assertEqual(issues, ["pyappify version is '1.0.31'; expected '1.0.30'"])

    def test_missing_distribution_is_reported(self):
        not_found = pc.importlib.metadata.PackageNotFoundError("pyappify")
        with patch.object(pc.importlib.metadata, "version", side_effect=not_found):
            self.assertIsNone(pc.installed_pyappify_version())
            issues = pc.pyappify_contract_issues(
                SIMPLE_CONTRACT, resolver=_resolver(self._modules()))
        self.assertEqual(issues, ["pyappify version is None; expected '1.0.30'"])

    def test_missing_attribute_module_and_callable_are_reported(self):
        module = self._modules()
        del module["fake.members"].VALUE
        module["fake.members"].run = "not callable"
        issues = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30", resolver=_resolver(module))
        self.assertTrue(any("fake.members.VALUE is missing" in issue for issue in issues), issues)
        self.assertTrue(any("fake.members.run is not callable" in issue for issue in issues), issues)

        missing_module_issues = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30", resolver=_resolver({}))
        self.assertTrue(any("is missing" in issue for issue in missing_module_issues))
        self.assertGreaterEqual(len(missing_module_issues), 3)

    def test_changed_signature_is_reported(self):
        issues = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30",
            resolver=_resolver(self._modules(run=lambda value: None)))
        self.assertIn(
            "fake.members.run signature is (value); expected (value, flag=True)", issues)

    def test_constant_drift_and_dict_subset_are_reported(self):
        modules = self._modules(MODE="b", ERRORS={1: "changed", 2: "two", 3: "extra"})
        issues = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30", resolver=_resolver(modules))
        self.assertIn("fake.members.MODE is 'b'; expected 'a'", issues)
        self.assertTrue(any("ERRORS[1]" in issue for issue in issues), issues)
        self.assertFalse(any("ERRORS[2]" in issue for issue in issues), issues)
        self.assertFalse(any("ERRORS[3]" in issue for issue in issues), issues)

        non_mapping = pc.pyappify_contract_issues(
            SIMPLE_CONTRACT, version="1.0.30",
            resolver=_resolver(self._modules(ERRORS=[("one", 1)])))
        self.assertTrue(any("expected a mapping" in issue for issue in non_mapping), non_mapping)


class TestInstallersFailClosed(unittest.TestCase):
    def _assert_contract_error(self, logger):
        messages = [str(call.args[0]) for call in logger.error.call_args_list if call.args]
        self.assertTrue(any("contract mismatch" in message for message in messages), messages)

    def test_mirror_installer_leaves_pyappify_untouched_on_mismatch(self):
        from pyappify import package_range, package_update
        from src import update_mirror as um

        was_installed = um._installed
        was_original = um._original_ordered_sources
        before = (
            package_update._open,
            package_update._ordered_sources,
            package_range.RemoteFile._open,
        )
        try:
            um._installed = False
            with patch.object(um, "update_mirror_contract_issues",
                              return_value=["pyappify.package_update._open is missing"]), \
                    patch.object(um, "logger") as logger:
                self.assertIs(um.install_update_mirror(), False)
            self._assert_contract_error(logger)
            self.assertFalse(um._installed)
            self.assertIs(um._original_ordered_sources, was_original)
            self.assertEqual(
                (package_update._open, package_update._ordered_sources,
                 package_range.RemoteFile._open),
                before)
        finally:
            um._installed = was_installed
            um._original_ordered_sources = was_original

    def test_versions_installer_leaves_pyappify_untouched_on_mismatch(self):
        import pyappify
        from pyappify import package_update, versions
        from src import update_versions as uv

        was_installed = uv._installed
        before = (
            versions.is_greater_version,
            versions.sort_version_tags,
            pyappify.is_greater_version,
            package_update.is_greater_version,
            package_update.sort_version_tags,
        )
        try:
            uv._installed = False
            with patch.object(uv, "update_versions_contract_issues",
                              return_value=["pyappify.versions.is_greater_version is missing"]), \
                    patch.object(uv, "logger") as logger:
                self.assertIs(uv.install_update_versions(), False)
            self._assert_contract_error(logger)
            self.assertFalse(uv._installed)
            self.assertEqual(
                (versions.is_greater_version, versions.sort_version_tags,
                 pyappify.is_greater_version, package_update.is_greater_version,
                 package_update.sort_version_tags),
                before)
        finally:
            uv._installed = was_installed

    def test_dev_source_installer_leaves_upstream_untouched_on_mismatch(self):
        import pyappify
        from ok.ui.qt.about import AboutTab as about_tab_ui
        from ok.ui.qt.about import MirrorChyan as mirror_ui
        from src import dev_update_source as dus

        names = (
            "get_update_sources", "set_update_source", "set_mirrorchyan_cdk",
            "set_mirrorchyan_rid", "check_mirrorchyan_cdk", "get_version_list",
        )
        was_installed = dus._installed
        was_rid = dus._rid
        try:
            dus._installed = False
            dus._rid = "old-rid"
            before = {name: getattr(pyappify, name) for name in names}
            mirror_before = mirror_ui.setup_mirrorchyan
            about_before = about_tab_ui.setup_mirrorchyan
            with patch.object(pyappify, "is_package_install", lambda: False), \
                    patch.object(dus, "dev_update_source_contract_issues",
                                 return_value=["pyappify.get_update_sources is missing"]), \
                    patch.object(dus, "logger") as logger:
                self.assertIs(dus.install_dev_update_source("new-rid"), False)
            self._assert_contract_error(logger)
            self.assertFalse(dus._installed)
            self.assertEqual(dus._rid, "old-rid")
            for name in names:
                self.assertIs(getattr(pyappify, name), before[name], name)
            self.assertIs(mirror_ui.setup_mirrorchyan, mirror_before)
            self.assertIs(about_tab_ui.setup_mirrorchyan, about_before)
        finally:
            dus._installed = was_installed
            dus._rid = was_rid


class TestFacadeUpdateInstallers(unittest.TestCase):
    def test_facade_installs_update_adapters_once(self):
        script = "\n".join([
            "from src.compat.ok_script import _install_updates",
            "from src import update_mirror as um, update_versions as uv, dev_update_source as dus",
            "import pyappify",
            "from pyappify import package_range, package_update, versions",
            "def snapshot():",
            "    return (",
            "        package_update._open, package_update._ordered_sources,",
            "        package_range.RemoteFile._open,",
            "        versions.is_greater_version, versions.sort_version_tags,",
            "        pyappify.get_update_sources, pyappify.set_update_source,",
            "        pyappify.set_mirrorchyan_cdk, pyappify.set_mirrorchyan_rid,",
            "        pyappify.check_mirrorchyan_cdk, pyappify.get_version_list,",
            "    )",
            "_install_updates('yiboTvT_ok-spa')",
            "first = snapshot()",
            "assert um._installed and uv._installed and dus._installed",
            "_install_updates('yiboTvT_ok-spa')",
            "assert snapshot() == first",
            "assert um.install_update_mirror() is True",
            "assert uv.install_update_versions() is True",
            "assert dus.install_dev_update_source('yiboTvT_ok-spa') is True",
            "assert snapshot() == first",
            "print('UPDATE_ADAPTERS_ONCE_OK')",
        ])
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
        result = subprocess.run(
            [sys.executable, "-c", script], cwd=ROOT, env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
        )
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("UPDATE_ADAPTERS_ONCE_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
