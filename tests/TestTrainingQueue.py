"""Offline tests for the opt-in ordered training queue."""
from types import SimpleNamespace
from dataclasses import FrozenInstanceError
import unittest
from unittest.mock import Mock, patch

from ok.task.exceptions import TaskDisabledException

from src import training_options, training_queue
from src.tasks.AutoDailyTask import AutoDailyTask
from src.tasks.AutoTrainingTask import AutoTrainingTask
from src.training import TrainingReport, training_report_text


def _item(category_index=0, dungeon_index=0, rounds=1):
    category = training_options.SUPPORTED_CATEGORIES[category_index]
    dungeons = training_options.dungeons_in(category)
    return training_queue.QueueItem(
        category=category,
        dungeon=dungeons[dungeon_index % len(dungeons)],
        rounds=rounds,
    )


class _LogSession:
    def __init__(self):
        self.logs = []
        self.task = None

    def log(self, text):
        self.logs.append(text)


def _report(outcome="completed", **overrides):
    values = dict(
        outcome=outcome, mode="fixed", dungeon="dungeon", requested_runs=1,
        confirmed_runs=1, confirmed_points=30, started_battles=1,
        claim_confirmed=True, returned_home=True, notes=[],
    )
    values.update(overrides)
    return TrainingReport(**values)


class _Factory:
    """Return scripted results in call order while recording every option."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def __call__(self, item, **options):
        self.calls.append((item, options))
        result = self.results.pop(0)
        if isinstance(result, BaseException):
            raise result
        return SimpleNamespace(run=lambda: result)


class TestTrainingQueueSettings(unittest.TestCase):
    def test_every_category_dungeon_and_round_count_round_trips(self):
        count = 0
        for category in training_options.SUPPORTED_CATEGORIES:
            for dungeon in training_options.dungeons_in(category):
                for rounds in range(training_queue.QUEUE_MIN_ROUNDS,
                                    training_queue.QUEUE_MAX_ROUNDS + 1):
                    item = training_queue.QueueItem(
                        category=category, dungeon=dungeon, rounds=rounds)
                    label = f"{category} · {dungeon} · {rounds} 场"
                    self.assertEqual(item.label, label)
                    # Structured entries and labels written by earlier releases
                    # describe the same item.
                    self.assertEqual(training_queue.parse_queue([item.to_config()]), (item,))
                    self.assertEqual(training_queue.parse_queue([label]), (item,))
                    self.assertEqual(item.to_config(), {
                        "category": category, "dungeon": dungeon, "rounds": rounds})
                    count += 1
        self.assertGreater(count, 0)

    def test_parse_queue_keeps_order_and_duplicates_and_serializes_structured_values(self):
        first = _item(0, 0, 1)
        second = _item(1, 0, 3)
        self.assertEqual(training_queue.parse_queue([]), ())
        self.assertEqual(
            training_queue.parse_queue(
                [second.to_config(), first.label, second.to_config()]),
            (second, first, second),
        )
        self.assertEqual(
            training_queue.to_config([second, first, second]),
            [second.to_config(), first.to_config(), second.to_config()],
        )

    def test_parse_queue_rejects_bad_values_and_reports_the_entry_number(self):
        first = _item(0, 0, 1)
        other_category = training_options.SUPPORTED_CATEGORIES[1]
        other_dungeon = training_options.dungeons_in(other_category)[0]
        self.assertNotIn(other_dungeon, training_options.dungeons_in(first.category))
        for bad in (
            None, (), "not a list", {"label": first.label},
            [1], ["unknown entry"],
            [first.label] * (training_queue.QUEUE_MAX_ITEMS + 1),
            [{"category": first.category, "dungeon": first.dungeon}],
            [{**first.to_config(), "extra": 1}],
            [{**first.to_config(), "rounds": 0}],
            [{**first.to_config(), "rounds": 9}],
            [{**first.to_config(), "rounds": True}],
            [{**first.to_config(), "rounds": "1"}],
            [{**first.to_config(), "rounds": 1.0}],
            [{**first.to_config(), "category": "不存在的分类"}],
            [{**first.to_config(), "category": training_options.NOT_SELECTED}],
            [{**first.to_config(), "dungeon": other_dungeon}],
            ["不存在的分类 · 副本 · 1 场"],
            ["分类 · 副本 · 0 场"],
        ):
            with self.assertRaises(training_queue.QueueError, msg=repr(bad)):
                training_queue.parse_queue(bad)
        with self.assertRaisesRegex(training_queue.QueueError, "at most 8"):
            training_queue.parse_queue([first.to_config()] * 9)
        with self.assertRaisesRegex(training_queue.QueueError, "entry 2 must be a valid"):
            training_queue.parse_queue([first.to_config(), {"category": first.category}])

    def test_read_is_off_unless_explicitly_enabled_and_non_empty(self):
        item = _item(0, 0, 1)
        config = {training_queue.TRAINING_QUEUE: [item.to_config()]}
        self.assertEqual(training_queue.read(config), ())
        config[training_queue.TRAINING_QUEUE_ENABLED] = 1
        self.assertEqual(training_queue.read(config), ())
        config[training_queue.TRAINING_QUEUE_ENABLED] = True
        self.assertEqual(training_queue.read(config), (item,))
        config[training_queue.TRAINING_QUEUE] = []
        with self.assertRaisesRegex(training_queue.QueueError, "empty"):
            training_queue.read(config)
        config[training_queue.TRAINING_QUEUE] = None
        with self.assertRaisesRegex(training_queue.QueueError, "list"):
            training_queue.read(config)

    def test_configure_installs_defaults_without_a_generic_option_catalog(self):
        task = SimpleNamespace(default_config={}, config_type={}, config_description={})
        training_queue.configure(task)
        self.assertIs(task.default_config[training_queue.TRAINING_QUEUE_ENABLED], False)
        self.assertEqual(task.default_config[training_queue.TRAINING_QUEUE], [])
        # The dedicated row editor owns the queue; the generic list editor must
        # not receive an option catalog that would filter structured entries.
        self.assertEqual(task.config_type[training_queue.TRAINING_QUEUE], {})
        self.assertFalse(hasattr(training_queue, "QUEUE_OPTIONS"))
        self.assertFalse(hasattr(training_queue, "QUEUE_ENTRIES"))
        self.assertEqual(task.config_description[training_queue.TRAINING_QUEUE_ENABLED],
                         training_queue.QUEUE_ENABLED_HELP)
        self.assertEqual(task.config_description[training_queue.TRAINING_QUEUE],
                         training_queue.QUEUE_LIST_HELP)

    def test_validation_reports_bad_switch_and_queue_values(self):
        item = _item(0, 0, 1)
        self.assertIsNone(training_queue.validation_error(
            training_queue.TRAINING_QUEUE_ENABLED, False))
        self.assertIsNone(training_queue.validation_error(
            training_queue.TRAINING_QUEUE, [item.to_config()] * 8))
        self.assertIsNotNone(training_queue.validation_error(
            training_queue.TRAINING_QUEUE_ENABLED, "yes"))
        self.assertIsNotNone(training_queue.validation_error(
            training_queue.TRAINING_QUEUE, ["unknown entry"]))
        self.assertIsNotNone(training_queue.validation_error(
            training_queue.TRAINING_QUEUE, [item.to_config()] * 9))
        self.assertIsNone(training_queue.validation_error("other", object()))


class TestTrainingQueueRunner(unittest.TestCase):
    def _items(self, *specs):
        return tuple(_item(*spec) if isinstance(spec, tuple) else spec for spec in specs)

    def test_runs_entries_in_order_with_shared_options_and_aggregates(self):
        items = self._items((0, 0, 1), (1, 0, 3))
        factory = _Factory([
            _report(confirmed_runs=1, confirmed_points=30, started_battles=1,
                    notes=["first entry note"]),
            _report(confirmed_runs=3, confirmed_points=90, started_battles=3,
                    dungeon=items[1].dungeon, notes=["second entry note"]),
        ])
        session = _LogSession()
        journal = object()
        runner = training_queue.TrainingQueueRunner(
            session, items, multiplier="2x", reserve=30, combat_timeout=180,
            poll=.1, stability_timeout=3.5, journal=journal, runner_factory=factory,
        )
        report = runner.run()
        self.assertEqual([item for item, _ in factory.calls], list(items))
        for (item, options) in factory.calls:
            self.assertEqual(options, {
                "mode": "fixed", "limit_runs": item.rounds, "multiplier": "2x",
                "reserve": 30, "dungeon": item.dungeon, "combat_timeout": 180.0,
                "poll": .1, "stability_timeout": 3.5, "journal": journal,
                "skip_unavailable": True,
            })
        self.assertEqual(report.outcome, "completed")
        self.assertEqual(report.mode, "queue")
        self.assertEqual(report.requested_runs, sum(item.rounds for item in items))
        self.assertEqual(report.confirmed_runs, 4)
        self.assertEqual(report.confirmed_points, 120)
        self.assertEqual(report.started_battles, 4)
        self.assertEqual(report.reserved_stamina, 30)
        self.assertTrue(report.claim_confirmed and report.returned_home)
        self.assertEqual(report.policy, runner.policy.as_dict())
        self.assertEqual(report.policy, {
            "multiplier": "2x", "reserve": 30, "combat_timeout": 180.0,
            "skip_unavailable": True, "stamina_unit": 30,
        })
        self.assertEqual(report.estimate["planned_runs"], 4)
        self.assertEqual(report.estimate["min_stamina"], 240)
        self.assertEqual(report.estimate["max_stamina"], 240)
        self.assertEqual(report.estimate["policy"], report.policy)
        self.assertEqual(
            [(entry["planned_runs"], entry["min_stamina"], entry["max_stamina"])
             for entry in report.estimate["entries"]],
            [(1, 60, 60), (3, 180, 180)])
        self.assertEqual([entry["label"] for entry in report.queue_items],
                         [item.label for item in items])
        self.assertEqual([entry["confirmed_points"] for entry in report.queue_items], [30, 90])
        self.assertEqual(
            [(entry["estimated_min_stamina"], entry["estimated_max_stamina"])
             for entry in report.queue_items], [(60, 60), (180, 180)])
        self.assertIn("first entry note", report.notes)
        self.assertIn("second entry note", report.notes)
        self.assertTrue(any("entry 1/2" in note for note in report.notes))
        self.assertEqual(session.logs,
                         [note for note in report.notes if note.startswith("Training queue")])
        text = training_report_text(report)
        self.assertIn("Queue entries run: 2.", text)
        self.assertIn(items[0].label, text)
        self.assertIn("verified 3/3 run(s), stamina spent 90", text)
        self.assertIn("Queue policy: multiplier=2x, reserve=30, combat timeout=180.0s, "
                      "skip indirect=True", text)
        self.assertIn("Queue plan: 4 run(s), estimated stamina 240", text)

    def test_estimate_uses_planning_range_for_auto_and_exact_price_for_fixed_rates(self):
        items = (_item(0, 0, 2), _item(1, 0, 1))
        expected = {
            "auto": ((60, 120), (30, 60), 90, 180),
            "1x": ((60, 60), (30, 30), 90, 90),
            "2x": ((120, 120), (60, 60), 180, 180),
        }
        for multiplier, (first, second, low, high) in expected.items():
            with self.subTest(multiplier=multiplier):
                policy = training_queue.QueuePolicy(
                    multiplier=multiplier, reserve=30, combat_timeout=180.0)
                estimate = training_queue.estimate_queue(items, policy)
                self.assertEqual(estimate.planned_runs, 3)
                self.assertEqual(
                    [(entry.min_stamina, entry.max_stamina) for entry in estimate.entries],
                    [first, second])
                self.assertEqual((estimate.min_stamina, estimate.max_stamina), (low, high))
                self.assertEqual(estimate.as_dict()["policy"], policy.as_dict())
                text = training_queue.estimate_text(estimate)
                span = f"{low}" if low == high else f"{low}–{high}"
                self.assertIn(f"Plan: 3 run(s), estimated stamina {span}.", text)
                self.assertIn(f"up to {first[0]}–{first[1]} stamina"
                              if first[0] != first[1] else f"up to {first[0]} stamina", text)
        with self.assertRaises(ValueError):
            training_queue.estimate_queue([], "not a policy")
        self.assertEqual(training_queue.estimate_text(
            training_queue.estimate_queue([], training_queue.QueuePolicy())), "")

    def test_policy_snapshot_reads_task_config_and_ignores_invalid_values(self):
        constants = training_options
        config = {
            "Training Claim Multiplier": "2x",
            constants.TRAINING_RESERVED_STAMINA: 30,
            "Training Combat Timeout (s)": 180,
        }
        policy = training_queue.policy_from_config(config)
        self.assertEqual(policy, training_queue.QueuePolicy(
            multiplier="2x", reserve=30, combat_timeout=180.0, skip_unavailable=True))
        with self.assertRaises(FrozenInstanceError):
            policy.reserve = 0
        fallback = training_queue.policy_from_config({
            "Training Claim Multiplier": "4x",
            constants.TRAINING_RESERVED_STAMINA: 999,
            "Training Combat Timeout (s)": float("nan"),
        })
        self.assertEqual((fallback.multiplier, fallback.reserve), ("auto", 0))
        self.assertGreater(fallback.combat_timeout, 0)
        # A snapshot keeps its values even if the caller mutates its input.
        config["Training Claim Multiplier"] = "1x"
        config[constants.TRAINING_RESERVED_STAMINA] = 0
        self.assertEqual((policy.multiplier, policy.reserve), ("2x", 30))

    def test_safely_skipped_entry_continues_with_the_next_entry(self):
        items = self._items((0, 0, 1), (1, 0, 3))
        skipped = _report(outcome="skipped", confirmed_runs=0, confirmed_points=0,
                          started_battles=0, claim_confirmed=False, returned_home=True,
                          reason="没有副本直达按钮；已退回世界主界面")
        factory = _Factory([
            skipped,
            _report(confirmed_runs=3, confirmed_points=90, started_battles=3,
                    dungeon=items[1].dungeon),
        ])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "completed")
        self.assertEqual(len(factory.calls), 2)
        self.assertEqual((report.confirmed_runs, report.confirmed_points,
                          report.started_battles), (3, 90, 3))
        self.assertTrue(report.claim_confirmed and report.returned_home)
        self.assertEqual([entry["outcome"] for entry in report.queue_items],
                         ["skipped", "completed"])
        self.assertTrue(any("entry 1/2 skipped safely" in note for note in report.notes))
        self.assertIn("Queue entries run: 2 (1 skipped)", training_report_text(report))

    def test_all_entries_skipped_safely_ends_as_skipped_without_claim(self):
        items = self._items((0, 0, 1), (1, 0, 2))
        factory = _Factory([
            _report(outcome="skipped", confirmed_runs=0, confirmed_points=0,
                    started_battles=0, claim_confirmed=False, returned_home=True,
                    reason="没有副本直达按钮"),
            _report(outcome="skipped", confirmed_runs=0, confirmed_points=0,
                    started_battles=0, claim_confirmed=False, returned_home=True,
                    reason="没有副本直达按钮"),
        ])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "skipped")
        self.assertEqual(len(factory.calls), 2)
        self.assertEqual((report.confirmed_runs, report.confirmed_points,
                          report.started_battles), (0, 0, 0))
        self.assertFalse(report.claim_confirmed)
        self.assertTrue(report.returned_home)
        self.assertIn("no stamina was spent", report.reason)
        self.assertEqual(len(report.queue_items), 2)
        self.assertIn("(2 skipped)", training_report_text(report))

    def test_skipped_entry_that_did_not_return_home_stops_the_queue(self):
        items = self._items((0, 0, 1), (1, 0, 2))
        factory = _Factory([
            _report(outcome="skipped", confirmed_runs=0, confirmed_points=0,
                    started_battles=0, claim_confirmed=False, returned_home=False,
                    reason="未确认世界主界面"),
            _report(),
        ])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "failed")
        self.assertEqual(len(factory.calls), 1)
        self.assertEqual(len(report.queue_items), 1)
        self.assertIn("未确认世界主界面", report.reason)

    def test_skip_policy_can_be_disabled_and_is_forwarded_to_each_runner(self):
        factory = _Factory([_report()])
        runner = training_queue.TrainingQueueRunner(
            _LogSession(), (_item(0, 0, 1),), runner_factory=factory,
            skip_unavailable=False)
        report = runner.run()
        self.assertFalse(factory.calls[0][1]["skip_unavailable"])
        self.assertFalse(report.policy["skip_unavailable"])
        self.assertFalse(report.estimate["policy"]["skip_unavailable"])

    def test_non_completed_entry_stops_queue_without_running_later_entries(self):
        items = self._items((0, 0, 1), (0, 0, 2), (1, 0, 1))
        factory = _Factory([
            _report(confirmed_runs=1, confirmed_points=30, started_battles=1),
            _report(outcome="blocked", confirmed_runs=0, confirmed_points=0,
                    started_battles=1, claim_confirmed=False, reason="pending review"),
            _report(),
        ])
        runner = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory)
        report = runner.run()
        self.assertEqual(report.outcome, "blocked")
        self.assertEqual(len(factory.calls), 2)
        self.assertEqual(report.reason,
                         f"Queue stopped at entry 2/3 ({items[1].label}): pending review")
        self.assertEqual(len(report.queue_items), 2)
        self.assertEqual(report.queue_items[1]["outcome"], "blocked")
        self.assertEqual(report.confirmed_runs, 1)
        self.assertEqual(report.confirmed_points, 30)
        self.assertTrue(report.claim_confirmed)
        self.assertTrue(report.returned_home)

    def test_partial_entry_stops_queue_and_keeps_partial_outcome(self):
        items = self._items((0, 0, 1), (0, 0, 2))
        factory = _Factory([
            _report(outcome="partial", confirmed_runs=1, confirmed_points=30,
                    reason="second battle not verified"),
            _report(),
        ])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "partial")
        self.assertEqual(len(factory.calls), 1)
        self.assertIn("second battle not verified", report.reason)

    def test_completed_entry_without_world_return_fails_and_stops(self):
        items = self._items((0, 0, 1), (0, 0, 2))
        factory = _Factory([
            _report(returned_home=False, reason=""),
            _report(),
        ])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "failed")
        self.assertEqual(len(factory.calls), 1)
        self.assertIn("did not confirm the world HUD", report.reason)
        self.assertEqual(report.queue_items[0]["outcome"], "completed")
        self.assertFalse(report.queue_items[0]["returned_home"])

    def test_exception_fails_queue_and_reports_entry(self):
        items = self._items((0, 0, 1), (0, 0, 2))
        factory = _Factory([RuntimeError("boom"), _report()])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "failed")
        self.assertEqual(len(factory.calls), 1)
        self.assertIn("Unexpected RuntimeError while running this entry: boom", report.reason)
        self.assertEqual(report.queue_items[0]["outcome"], "failed")

    def test_task_cancellation_is_stopped_not_failed(self):
        items = self._items((0, 0, 1), (0, 0, 2))
        factory = _Factory([TaskDisabledException(), _report()])
        report = training_queue.TrainingQueueRunner(
            _LogSession(), items, runner_factory=factory).run()
        self.assertEqual(report.outcome, "stopped")
        self.assertEqual(len(factory.calls), 1)
        self.assertIn("stopped", report.reason.lower())

    def test_rejects_unrunnable_constructor_inputs(self):
        item = _item(0, 0, 1)
        session = _LogSession()
        for kwargs in (dict(items=()),
                       dict(items=(item,) * 9),
                       dict(items=("not an item",)),
                       dict(items=(item,), multiplier="4x"),
                       dict(items=(item,), reserve=True),
                       dict(items=(item,), reserve=241),
                       dict(items=(item,), reserve=-1),
                       dict(items=(item,), reserve="30")):
            with self.assertRaises(ValueError, msg=repr(kwargs)):
                training_queue.TrainingQueueRunner(session, **kwargs)


class TestAutoDailyTaskQueueBranch(unittest.TestCase):
    def _task(self):
        task = AutoDailyTask(Mock(), None)
        task.config = dict(task.default_config)
        task.config.update({
            "Training Mode": training_options.TRAINING_MODE_FIXED,
            "Training Runs": 4,
            "Training Claim Multiplier": "2x",
            "Training Reserved Stamina": 30,
            "Training Combat Timeout (s)": 180.0,
        })
        return task

    def test_enabled_queue_uses_queue_runner_and_ignores_single_dungeon_fields(self):
        task = self._task()
        first = _item(0, 0, 1)
        second = _item(1, 0, 3)
        task.config.update({
            training_queue.TRAINING_QUEUE_ENABLED: True,
            training_queue.TRAINING_QUEUE: [first.to_config(), second.to_config()],
        })
        queue_report = training_queue.TrainingQueueReport(
            outcome="completed", mode="queue", returned_home=True,
            claim_confirmed=True, requested_runs=9, confirmed_runs=9,
            confirmed_points=270, started_battles=9,
            notes=["Training queue · entry 1/2: test"],
            queue_items=[{
                "label": first.label, "rounds": 1, "outcome": "completed",
                "confirmed_runs": 1, "confirmed_points": 30,
            }],
        )
        with patch("src.tasks.AutoDailyTask.TaskRewardsSession") as session_cls, \
                patch("src.tasks.AutoDailyTask.TrainingRunner") as single_cls, \
                patch.object(training_queue, "TrainingQueueRunner") as queue_cls:
            queue_cls.return_value.run.return_value = queue_report
            report, result = task._run_training()
        self.assertIs(report, queue_report)
        single_cls.assert_not_called()
        queue_cls.assert_called_once()
        args, kwargs = queue_cls.call_args
        self.assertIs(args[0], session_cls.return_value)
        self.assertEqual(args[1], (first, second))
        self.assertEqual(kwargs, {"multiplier": "2x", "combat_timeout": 180.0,
                                  "reserve": 30})
        self.assertEqual(result.module, "auto_training")
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.success)
        self.assertEqual(result.outcome, "completed")
        self.assertTrue(result.returned_home and result.claim_confirmed)
        self.assertIn("Queue entries run: 1.", result.report)

    def test_enabled_empty_or_invalid_queue_returns_not_applicable_without_running(self):
        for value, phrase in (
            ([], "empty"),
            (["unknown entry"], "must be a valid category, dungeon and 1–8 runs"),
            ("not a list", "list"),
        ):
            with self.subTest(value=value):
                task = self._task()
                task.config.update({
                    training_queue.TRAINING_QUEUE_ENABLED: True,
                    training_queue.TRAINING_QUEUE: value,
                })
                with patch.object(training_queue, "TrainingQueueRunner") as queue_cls, \
                        patch("src.tasks.AutoDailyTask.TrainingRunner") as single_cls:
                    report, result = task._run_training()
                self.assertEqual(report.outcome, "not_applicable")
                self.assertEqual(report.mode, "queue")
                self.assertIn(phrase, report.reason)
                self.assertIsNone(result)
                queue_cls.assert_not_called()
                single_cls.assert_not_called()

    def test_disabled_queue_keeps_single_dungeon_runner(self):
        task = self._task()
        first = _item(0, 0, 1)
        category = training_options.SUPPORTED_CATEGORIES[0]
        dungeon = training_options.dungeons_in(category)[0]
        task.config.update({
            training_options.TRAINING_DUNGEON_CATEGORY: category,
            category: dungeon,
            training_queue.TRAINING_QUEUE_ENABLED: False,
            training_queue.TRAINING_QUEUE: [first.to_config()],
        })
        single_report = _report(mode="fixed", dungeon=dungeon, requested_runs=4,
                                confirmed_runs=4, confirmed_points=120, started_battles=4)
        with patch("src.tasks.AutoDailyTask.TaskRewardsSession") as session_cls, \
                patch("src.tasks.AutoDailyTask.TrainingRunner") as single_cls, \
                patch.object(training_queue, "TrainingQueueRunner") as queue_cls:
            single_cls.return_value.run.return_value = single_report
            report, result = task._run_training()
        self.assertIs(report, single_report)
        queue_cls.assert_not_called()
        single_cls.assert_called_once()
        args, kwargs = single_cls.call_args
        self.assertIs(args[0], session_cls.return_value)
        self.assertEqual(kwargs["mode"], "fixed")
        self.assertEqual(kwargs["limit_runs"], 4)
        self.assertEqual(kwargs["dungeon"], dungeon)
        self.assertEqual(kwargs["multiplier"], "2x")
        self.assertEqual(kwargs["reserve"], 30)
        self.assertEqual(kwargs["combat_timeout"], 180.0)
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.success)

    def test_standalone_task_registers_structured_queue_settings(self):
        task = AutoTrainingTask(Mock(), None)
        item = _item(0, 0, 1)
        self.assertIs(task.default_config[training_queue.TRAINING_QUEUE_ENABLED], False)
        self.assertEqual(task.default_config[training_queue.TRAINING_QUEUE], [])
        self.assertEqual(task.config_type[training_queue.TRAINING_QUEUE], {})
        self.assertEqual(task.config_description[training_queue.TRAINING_QUEUE_ENABLED],
                         training_queue.QUEUE_ENABLED_HELP)
        self.assertEqual(task.config_description[training_queue.TRAINING_QUEUE],
                         training_queue.QUEUE_LIST_HELP)
        self.assertIsNone(task.validate_config(training_queue.TRAINING_QUEUE, []))
        self.assertIsNone(task.validate_config(
            training_queue.TRAINING_QUEUE, [item.to_config()]))
        self.assertIsNotNone(task.validate_config(
            training_queue.TRAINING_QUEUE, [item.to_config()] * 9))
        self.assertIsNotNone(task.validate_config(
            training_queue.TRAINING_QUEUE, ["unknown entry"]))


if __name__ == "__main__":
    unittest.main()
