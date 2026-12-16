import json
import tempfile
import unittest
from pathlib import Path

from src.template_groups import (
    GROUPS_FILE,
    MAX_GROUP_NAME_LENGTH,
    TemplateGroupBook,
    TemplateGroupError,
    groups_path_for_coco,
    validate_group_name,
)


class TestTemplateGroups(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.folder = Path(self._temp.name)
        self.coco = self.folder / 'coco_annotations.json'
        self.path = self.folder / GROUPS_FILE
        self.book = TemplateGroupBook.for_coco(self.coco)

    def test_missing_sidecar_starts_empty_and_does_not_touch_coco(self):
        self.coco.write_text('{"images": [{"file_name": "1.png"}]}', encoding='utf-8')
        self.assertEqual(self.book.groups(), [])
        self.assertIsNone(self.book.group_of('1.png'))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.coco.read_text(encoding='utf-8'), '{"images": [{"file_name": "1.png"}]}')

    def test_create_group_trims_name_and_persists_json(self):
        name = self.book.create_group('  16:9 战斗  ')
        self.assertEqual(name, '16:9 战斗')
        self.assertEqual(self.book.groups(), ['16:9 战斗'])
        saved = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(saved, {'version': 1, 'groups': {'16:9 战斗': []}})
        reloaded = TemplateGroupBook.for_coco(self.coco)
        self.assertEqual(reloaded.groups(), ['16:9 战斗'])

    def test_rejects_invalid_and_case_insensitive_duplicate_names(self):
        self.book.create_group('Combat')
        for invalid in ('', '   ', 'a' * (MAX_GROUP_NAME_LENGTH + 1), 'bad\nname', 'bad\x00name'):
            with self.subTest(invalid=invalid), self.assertRaises(TemplateGroupError):
                validate_group_name(invalid)
        for duplicate in ('combat', ' Combat ', 'COMBAT'):
            with self.subTest(duplicate=duplicate), self.assertRaises(TemplateGroupError):
                self.book.create_group(duplicate)
        self.book.create_group('a' * MAX_GROUP_NAME_LENGTH)
        self.assertEqual(len(self.book.groups()), 2)

    def test_assign_moves_instead_of_duplicating_and_tracks_basenames(self):
        self.book.create_group('A')
        self.book.create_group('B')
        self.book.assign(r'C:\captures\1.png', 'A')
        self.book.assign('2.PNG', 'A')
        self.assertEqual(self.book.members('A'), ['1.png', '2.PNG'])
        self.book.assign('C:\\elsewhere\\1.PNG', 'B')
        self.assertEqual(self.book.members('A'), ['2.PNG'])
        self.assertEqual(self.book.members('B'), ['1.PNG'])
        self.assertEqual(self.book.group_of('1.png'), 'B')
        self.book.assign('2.png', None)
        self.assertIsNone(self.book.group_of('2.PNG'))
        self.assertNotIn('2.PNG', self.book.members('A'))
        with self.assertRaises(TemplateGroupError):
            self.book.assign('3.png', 'missing')
        self.assertEqual(TemplateGroupBook.for_coco(self.coco).members('B'), ['1.PNG'])

    def test_rename_and_delete_keep_templates_and_other_groups(self):
        self.book.create_group('Old')
        self.book.create_group('Other')
        self.book.assign('1.png', 'Old')
        self.book.assign('2.png', 'Other')
        self.assertEqual(self.book.rename_group('old', ' New '), 'New')
        self.assertEqual(self.book.groups(), ['New', 'Other'])
        self.assertEqual(self.book.members('New'), ['1.png'])
        with self.assertRaises(TemplateGroupError):
            self.book.rename_group('New', 'other')
        self.book.delete_group('new')
        self.assertEqual(self.book.groups(), ['Other'])
        self.assertIsNone(self.book.group_of('1.png'))
        self.assertEqual(self.book.members('Other'), ['2.png'])
        reloaded = TemplateGroupBook.for_coco(self.coco)
        self.assertEqual(reloaded.groups(), ['Other'])
        self.assertEqual(reloaded.members('Other'), ['2.png'])

    def test_prune_drops_deleted_files_and_malformed_sidecar_is_ignored(self):
        self.book.create_group('Keep')
        self.book.assign('1.png', 'Keep')
        self.book.assign('GONE.png', 'Keep')
        self.book.assign(r'D:\x\2.png', 'Keep')
        self.book.prune(['1.PNG', 'unrelated.png'])
        self.assertEqual(self.book.members('Keep'), ['1.png'])
        self.assertEqual(TemplateGroupBook.for_coco(self.coco).members('Keep'), ['1.png'])
        self.path.write_text('{broken', encoding='utf-8')
        self.assertEqual(TemplateGroupBook.for_coco(self.coco).groups(), [])
        self.path.write_text('{"version": 1, "groups": {"Good": ["1.png", 4, "1.PNG"], "bad\\u0000": []}}', encoding='utf-8')
        loaded = TemplateGroupBook.for_coco(self.coco)
        self.assertEqual(loaded.groups(), ['Good'])
        self.assertEqual(loaded.members('Good'), ['1.png'])

    def test_sidecar_lives_beside_coco_and_install_patches_lazy_tab_class(self):
        self.assertEqual(groups_path_for_coco(self.coco), self.path)
        import importlib

        module = importlib.import_module('ok.ui.qt.tasks.TemplateTab')
        from src.template_groups_ui import GroupedTemplateTab, install_template_groups

        original = module.TemplateTab
        try:
            if original is GroupedTemplateTab:
                Base = GroupedTemplateTab.__bases__[0]
            else:
                Base = original
            self.assertIs(install_template_groups(), GroupedTemplateTab)
            self.assertIs(module.TemplateTab, GroupedTemplateTab)
            self.assertTrue(issubclass(GroupedTemplateTab, Base))
        finally:
            module.TemplateTab = original


if __name__ == '__main__':
    unittest.main()
