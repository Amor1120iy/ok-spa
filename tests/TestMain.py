import os
import unittest

from ok.test.TaskTestCase import TaskTestCase

from src.config import config
from src.tasks.ScreenReadTask import ScreenReadTask

IMAGE = os.path.join(os.path.dirname(__file__), 'images', 'main.png')


class TestScreenReadTask(TaskTestCase):
    task_class = ScreenReadTask
    config = config

    def setUp(self):
        self.task.config.reset_to_default()

    def test_default_config(self):
        self.assertEqual(self.task.config.get("Left"), 0.0)
        self.assertEqual(self.task.config.get("Top"), 0.0)
        self.assertEqual(self.task.config.get("Right"), 1.0)
        self.assertEqual(self.task.config.get("Bottom"), 1.0)
        self.assertTrue(self.task.config.get("Save Screenshot"))

    def test_validate_region_accepts_valid_values(self):
        for key, value in (("Left", 0.1), ("Right", 0.9), ("Top", 0.1), ("Bottom", 0.9)):
            self.assertIsNone(self.task.validate_config(key, value), key)

    def test_validate_region_rejects_out_of_range(self):
        self.assertIsNotNone(self.task.validate_config("Left", -0.01))
        self.assertIsNotNone(self.task.validate_config("Left", 1.01))
        self.assertIsNotNone(self.task.validate_config("Top", -1))
        self.assertIsNotNone(self.task.validate_config("Bottom", 2))
        self.assertIsNotNone(self.task.validate_config("Left", "0.5"))

    def test_validate_region_rejects_inverted_or_empty_region(self):
        self.assertIsNotNone(self.task.validate_config("Left", 1.0))  # Left == Right，空区域
        self.assertIsNotNone(self.task.validate_config("Right", 0.0))  # Right == Left
        self.assertIsNotNone(self.task.validate_config("Top", 1.0))
        self.assertIsNotNone(self.task.validate_config("Bottom", 0.0))

    def test_run_recognizes_text_from_image(self):
        self.set_image(IMAGE)
        self.task.config["Left"] = 0.5
        self.task.config["Top"] = 0.5
        self.task.config["Right"] = 1.0
        self.task.config["Bottom"] = 1.0
        self.task.config["Save Screenshot"] = False
        self.task.run()
        count = self.task.info_get("Recognized Count")
        texts = self.task.info_get("Recognized Text")
        self.assertIsInstance(count, int)
        self.assertGreater(count, 0)
        self.assertIsInstance(texts, list)
        self.assertEqual(count, len(texts))
        joined = "".join(texts)
        self.assertIn("商城", joined)


if __name__ == '__main__':
    unittest.main()
