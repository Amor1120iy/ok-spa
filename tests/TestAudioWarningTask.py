import queue
import unittest
from unittest.mock import Mock, patch

import numpy as np
from ok.core.translation import get_translations

from src.audio_warning import (
    SAMPLE_RATE,
    WINDOW_SAMPLES,
    AudioWarningMatcher,
    AudioWarningMonitor,
    WarningEvent,
    highpass_array,
    normalize_window,
)
from src.tasks.AudioWarningTask import AudioWarningTask


class ShiftTolerantMatcherTest(unittest.TestCase):
    def test_finds_shifted_window_and_rejects_silence(self):
        rng = np.random.default_rng(7)
        raw = rng.standard_normal(24000).astype(np.float32)
        filtered = highpass_array(raw)
        template = normalize_window(filtered[7000:7000 + WINDOW_SAMPLES])
        matcher = AudioWarningMatcher(np.stack([template]))
        buffer = raw[3000:18000]
        score, lag = matcher.score_buffer(buffer)
        self.assertGreater(score, 0.85)
        self.assertLessEqual(abs(lag - 4000), 2)
        self.assertEqual(matcher.score_buffer(np.zeros(11000)), (0.0, 0))


class StubMatcher:
    def score_buffer(self, buffer):
        return 1.0, 0


class MonitorTest(unittest.TestCase):
    def test_cooldown_is_measured_in_stream_time(self):
        monitor = AudioWarningMonitor(
            Mock(), StubMatcher(), threshold=0.5, cooldown=0.6, hop_samples=2400
        )
        events = monitor.feed(np.zeros(SAMPLE_RATE))
        self.assertEqual([round(event.time, 2) for event in events], [0.2, 0.8])
        self.assertTrue(all(event.score == 1.0 for event in events))


class FakeMonitor:
    def __init__(self):
        self.events = queue.Queue()
        self.threshold = 0.7
        self.cooldown = 0.6
        self.running = True
        self.stopped = False
        self.error = None

    def start(self):
        self.running = True

    def is_alive(self):
        return self.running

    def stop(self):
        self.stopped = True
        self.running = False


class TestAudioWarningTask(unittest.TestCase):
    def make_task(self, monitor=None):
        task = AudioWarningTask(Mock(), None)
        task.config = dict(task.default_config)
        task.info_set = Mock()
        task.log_info = Mock()
        task.send_key = Mock()
        task.click = Mock()
        task.click_relative = Mock()
        task._is_foreground = lambda: True
        self.monitor = monitor or FakeMonitor()
        task._create_monitor = lambda process_name: self.monitor
        return task

    def test_registered_as_opt_in_shadow_trigger(self):
        from src.config import config

        self.assertIn(["src.tasks.AudioWarningTask", "AudioWarningTask"], config["trigger_tasks"])
        task = self.make_task()
        self.assertFalse(task.default_config["_enabled"])
        self.assertEqual(task.trigger_branch, "Combat Assist")
        self.assertEqual(task.default_config["Match Threshold"], 0.8)
        self.assertEqual(task.default_config["Cooldown (s)"], 0.6)

    def test_compiled_task_translation(self):
        task = self.make_task()
        tr = get_translations("zh_CN").gettext
        self.assertEqual(tr(task.name), "声音预警")
        self.assertNotEqual(tr(task.description), task.description)
        for text in (*task.config_description.keys(), *task.config_description.values()):
            self.assertNotEqual(tr(text), text)

    def test_validate_config(self):
        task = self.make_task()
        self.assertIsNone(task.validate_config("Match Threshold", 0.8))
        self.assertIsNotNone(task.validate_config("Match Threshold", 1.1))
        self.assertIsNotNone(task.validate_config("Match Threshold", True))
        self.assertIsNone(task.validate_config("Cooldown (s)", 0))
        self.assertIsNotNone(task.validate_config("Cooldown (s)", -1))
        self.assertIsNotNone(task.validate_config("Cooldown (s)", 11))
        self.assertIsNone(task.validate_config("Process Name", "game.exe"))
        self.assertIsNotNone(task.validate_config("Process Name", "  "))
        self.assertIsNone(task.validate_config("unknown", "ignored"))

    def test_logs_detection_without_sending_any_input(self):
        task = self.make_task()
        self.assertFalse(task.run())
        self.assertIs(task._monitor, self.monitor)
        self.monitor.events.put(WarningEvent(time=5.25, score=0.94))
        self.assertTrue(task.run())
        task.log_info.assert_called_with(
            "Audio warning detected (score=0.94); windup-v2 at 5.250s; shadow mode, no input sent.", notify=True
        )
        self.assertEqual(task.info_set.call_args_list[0].args, ("Last Warning", "0.94"))
        self.assertEqual(task.info_set.call_args_list[1].args, ("Detections", 1))
        task.send_key.assert_not_called()
        task.click.assert_not_called()
        task.click_relative.assert_not_called()

    def test_detection_is_dropped_when_game_not_in_foreground(self):
        task = self.make_task()
        task._is_foreground = lambda: False
        self.assertFalse(task.run())
        task.log_info.reset_mock()
        self.monitor.events.put(WarningEvent(time=5.25, score=0.94))
        self.assertFalse(task.run())
        task.log_info.assert_not_called()

    def test_dead_listener_is_reported_stopped_and_restarted_with_backoff(self):
        monitor = self.make_task()._create_monitor("game.exe")
        task = self.make_task(monitor)
        task.run()
        task._monitor.error = RuntimeError("process not found")
        monitor.running = False
        with patch("src.tasks.AudioWarningTask.time.monotonic", return_value=100.0):
            self.assertFalse(task.run())
        self.assertTrue(monitor.stopped)
        self.assertIsNone(task._monitor)
        task._create_monitor = Mock()
        with patch("src.tasks.AudioWarningTask.time.monotonic", return_value=101.0):
            self.assertFalse(task.run())
        task._create_monitor.assert_not_called()
        with patch("src.tasks.AudioWarningTask.time.monotonic", return_value=106.0):
            task._create_monitor.return_value = FakeMonitor()
            self.assertFalse(task.run())
        task._create_monitor.assert_called_once_with(task.default_config["Process Name"])

    def test_disable_stops_listener(self):
        task = self.make_task()
        task.config["_enabled"] = True
        task.run()
        task.disable()
        self.assertTrue(self.monitor.stopped)
        self.assertIsNone(task._monitor)
        self.assertFalse(task.config["_enabled"])


if __name__ == "__main__":
    unittest.main()
