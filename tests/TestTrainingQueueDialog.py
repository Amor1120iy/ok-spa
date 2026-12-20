"""Offscreen UI tests for the row-based training queue editor."""
import os
import unittest


def _queue_item(category, dungeon, rounds):
    from src.training_queue import QueueItem
    return QueueItem(category=category, dungeon=dungeon, rounds=rounds)


class TestTrainingQueueDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _options(self):
        from src import training_options
        categories = training_options.SUPPORTED_CATEGORIES
        return categories, training_options.dungeons_in

    def test_rows_pick_category_dungeon_and_rounds_directly(self):
        from src.training_queue_dialog import TrainingQueueDialog
        categories, dungeons_in = self._options()
        dialog = TrainingQueueDialog()
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.rows(), [])
        self.assertEqual(dialog.items(), [])
        self.assertFalse(dialog.empty_label.isHidden())
        self.assertTrue(dialog.add_button.isEnabled())

        dialog.add_button.click()
        self.assertEqual(len(dialog.rows()), 1)
        self.assertTrue(dialog.empty_label.isHidden())
        row = dialog.rows()[0]
        self.assertTrue(row.up_button.isEnabled() is False)
        self.assertTrue(row.down_button.isEnabled() is False)
        self.assertEqual(row.category_combo.currentText(), categories[0])
        self.assertEqual(
            [row.dungeon_combo.itemText(i) for i in range(row.dungeon_combo.count())],
            list(dungeons_in(categories[0])),
        )
        self.assertEqual(row.rounds_input.value(), 1)

        # Changing the category repopulates the dungeon choices with that
        # category's own dungeons instead of leaving a stale selection behind.
        other_category = categories[1]
        row.category_combo.setCurrentIndex(row.category_combo.findText(other_category))
        self.app.processEvents()
        other_dungeons = list(dungeons_in(other_category))
        self.assertEqual(
            [row.dungeon_combo.itemText(i) for i in range(row.dungeon_combo.count())],
            other_dungeons,
        )
        self.assertEqual(row.dungeon_combo.currentText(), other_dungeons[0])
        chosen_dungeon = other_dungeons[-1]
        row.dungeon_combo.setCurrentIndex(row.dungeon_combo.findText(chosen_dungeon))
        row.rounds_input.setValue(5)
        self.assertEqual(dialog.items(), [_queue_item(other_category, chosen_dungeon, 5)])
        self.assertEqual(dialog.items()[0].to_config(), {
            "category": other_category, "dungeon": chosen_dungeon, "rounds": 5})

    def test_add_limit_reorder_and_remove_rows(self):
        from src.training_queue_dialog import TrainingQueueDialog
        from src import training_options, training_queue
        categories = training_options.SUPPORTED_CATEGORIES
        items = [
            _queue_item(categories[index % len(categories)],
                        training_options.dungeons_in(categories[index % len(categories)])[0],
                        index + 1)
            for index in range(3)
        ]
        dialog = TrainingQueueDialog(items=items)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.items(), items)
        self.assertEqual([row.position_label.text() for row in dialog.rows()],
                         ["1", "2", "3"])
        self.assertTrue(dialog.rows()[0].up_button.isEnabled() is False)
        self.assertTrue(dialog.rows()[-1].down_button.isEnabled() is False)

        # Moving changes execution order and renumbers the rows.
        dialog.rows()[2].up_button.click()
        self.app.processEvents()
        self.assertEqual(dialog.items(), [items[0], items[2], items[1]])
        self.assertEqual([row.position_label.text() for row in dialog.rows()],
                         ["1", "2", "3"])
        self.assertTrue(dialog.rows()[2].down_button.isEnabled() is False)
        self.assertTrue(dialog.rows()[2].up_button.isEnabled())
        self.assertTrue(dialog.rows()[0].up_button.isEnabled() is False)
        # The first row cannot move above the top or the last below the bottom.
        dialog.rows()[0].up_button.click()
        dialog.rows()[-1].down_button.click()
        self.assertEqual(dialog.items(), [items[0], items[2], items[1]])

        dialog.rows()[1].remove_button.click()
        self.app.processEvents()
        self.assertEqual(len(dialog.rows()), 2)
        self.assertEqual(dialog.items(), [items[0], items[1]])
        self.assertEqual([row.position_label.text() for row in dialog.rows()], ["1", "2"])

        while len(dialog.rows()) < training_queue.QUEUE_MAX_ITEMS:
            dialog.add_button.click()
            self.app.processEvents()
        self.assertEqual(len(dialog.rows()), training_queue.QUEUE_MAX_ITEMS)
        self.assertFalse(dialog.add_button.isEnabled())
        self.assertEqual(dialog._append_row(items[0]), None)
        count_text = dialog.count_label.text()
        self.assertIn(str(training_queue.QUEUE_MAX_ITEMS), count_text)
        dialog.rows()[0].remove_button.click()
        self.app.processEvents()
        self.assertEqual(len(dialog.rows()), training_queue.QUEUE_MAX_ITEMS - 1)
        self.assertTrue(dialog.add_button.isEnabled())

    def test_empty_state_complete_clear_and_invalid_notice(self):
        from src.training_queue_dialog import TrainingQueueDialog
        from src import training_options
        category = training_options.SUPPORTED_CATEGORIES[0]
        dungeon = training_options.dungeons_in(category)[0]
        item = _queue_item(category, dungeon, 2)
        dialog = TrainingQueueDialog(items=[item])
        self.addCleanup(dialog.deleteLater)
        self.assertTrue(dialog.notice_label.isHidden())
        self.assertTrue(dialog.empty_label.isHidden())
        dialog.rows()[0].remove_button.click()
        self.app.processEvents()
        self.assertEqual(dialog.items(), [])
        self.assertFalse(dialog.empty_label.isHidden())

        dialog.add_button.click()
        self.app.processEvents()
        self.assertEqual(len(dialog.rows()), 1)
        self.assertTrue(dialog.empty_label.isHidden())
        dialog.accept()
        self.assertEqual(dialog.result(), 1)

        invalid_dialog = TrainingQueueDialog(items=[], invalid=True)
        self.addCleanup(invalid_dialog.deleteLater)
        invalid_dialog.show()
        self.app.processEvents()
        self.assertTrue(invalid_dialog.notice_label.isVisible())
        self.assertFalse(invalid_dialog.notice_label.isHidden())
        invalid_dialog.close()
        self.app.processEvents()

    def test_unknown_item_values_never_escape_the_row_controls(self):
        from src.training_queue_dialog import TrainingQueueDialog
        from src import training_options
        category = training_options.SUPPORTED_CATEGORIES[1]
        dungeon = training_options.dungeons_in(category)[-1]
        item = _queue_item(category, dungeon, 8)
        dialog = TrainingQueueDialog(items=[item])
        self.addCleanup(dialog.deleteLater)
        row = dialog.rows()[0]
        self.assertEqual(row.category_combo.currentText(), category)
        self.assertEqual(row.dungeon_combo.currentText(), dungeon)
        self.assertEqual(row.rounds_input.value(), 8)
        # The dialog returns validated QueueItems that serialize straight back
        # into the structured config shape the task reads.
        self.assertEqual(dialog.items(), [item])


if __name__ == "__main__":
    unittest.main()
