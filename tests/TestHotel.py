"""Offline tests for the Hilbert Hotel free-flow task (no real input or OCR)."""
from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from src.hotel import engine as hotel_engine
from src.hotel import vision
from src.hotel.engine import HotelEngine
from src.hotel.vision import FrameView, OcrWord


class StubView:
    """A scripted view with the same read-only surface as ``FrameView``."""

    def __init__(self, *, texts=None, wordmap=None, locs=None, frame=None):
        self.frame = (
            frame if frame is not None
            else np.full((1080, 1920, 3), 255, dtype=np.uint8)
        )
        self.text_scale = 3
        self.door_scale = 2
        self.texts = {tuple(k): v for k, v in (texts or {}).items()}
        self.wordmap = {tuple(k): tuple(v) for k, v in (wordmap or {}).items()}
        self.locs = {tuple(k): tuple(v) for k, v in (locs or {}).items()}

    def valid(self):
        return True

    def _valid(self):
        return self.valid()

    def text(self, box, *, scale=None):
        key = tuple(box)
        if key in self.texts:
            return self.texts[key]
        return "".join(self.wordmap.get(key, ()))

    def words(self, box, *, scale=None):
        key = tuple(box)
        if key in self.wordmap:
            return self.wordmap[key]
        value = self.texts.get(key, "")
        return (value,) if value else ()

    def locate(self, box, *, scale=None):
        return self.locs.get(tuple(box), ())


def slot_frame(available=("I", "II", "III")):
    frame = np.full((1080, 1920, 3), 255, dtype=np.uint8)
    for tier, center in zip(vision.TIERS, vision.SLOT_CENTERS):
        if tier not in available:
            frame[930:1005, center - 100:center + 130] = 0
    return frame


def registration_view(available=("I", "II", "III"), selected="II", mode_frame=None):
    wordmap = {}
    for tier, center in zip(vision.TIERS, vision.SLOT_CENTERS):
        wordmap[(center - 100, 930, center + 160, 1020)] = (tier,)
    texts = {
        vision.HEADER: vision.HOTEL,
        vision.REGISTER_TITLE: vision.LAYER,
        vision.REGISTER_DIFFICULTY: "难度" + selected,
        vision.REGISTER_BUTTON: "登记入住",
    }
    return StubView(
        texts=texts, wordmap=wordmap,
        frame=mode_frame if mode_frame is not None else slot_frame(available),
    )


def room_view(current=1, total=3, tier="I", *, doors=(), prompt=True, start=False):
    if tier == "I":
        hud_words = ("进度", f"{current}/{total}", vision._EASY)
        texts = {vision.ROOM_HUD_LINE: vision._EASY}
    else:
        hud_words = (f"辉煌岁月层级难度{tier}", "进度", f"{current}/{total}")
        texts = {}
    if prompt:
        texts[vision.ROOM_PROMPT] = "选择一扇门进入下一房间"
    if start:
        texts[vision.INTERACTION] = "开启战斗"
        texts[vision.INTERACTION_KEY] = "F"
        texts[vision.ROOM_START_HINT] = "与目标交互后开启战斗"
    locs = {}
    words = tuple(
        OcrWord("战斗", x=x - 40, y=300, width=80, height=30) for x in doors
    )
    if words:
        locs[vision.DOOR_SEARCH] = words
    return StubView(
        texts=texts,
        wordmap={vision.ROOM_HUD: hud_words},
        locs=locs,
    )


class FakeOcrTask:
    def __init__(self):
        self.calls = []

    def ocr(self, frame=None, **kwargs):
        self.calls.append((frame.shape, kwargs))
        return [SimpleNamespace(name=" 希尔伯特 旅馆 ", x=30, y=60, width=90, height=30)]


class TestFrameView(unittest.TestCase):
    def test_locate_maps_scaled_crop_back_to_reference_coordinates(self):
        task = FakeOcrTask()
        view = FrameView(np.zeros((1080, 1920, 3), dtype=np.uint8), task)
        words = view.locate((100, 50, 300, 150), scale=3)
        self.assertEqual(len(words), 1)
        word = words[0]
        self.assertEqual(word.text, "希尔伯特旅馆")
        self.assertEqual((word.x, word.y, word.width, word.height), (110, 70, 30, 10))
        self.assertEqual(task.calls[0][0], (300, 600, 3))
        self.assertEqual(task.calls[0][1]["threshold"], .80)
        self.assertFalse(task.calls[0][1]["log"])
        view.locate((100, 50, 300, 150), scale=3)
        self.assertEqual(len(task.calls), 1)

    def test_wrong_resolution_is_never_ocrd(self):
        task = FakeOcrTask()
        view = FrameView(np.zeros((1080, 1280, 3), dtype=np.uint8), task)
        self.assertFalse(view.valid())
        self.assertEqual(view.locate(vision.HEADER), ())
        self.assertEqual(task.calls, [])

    def test_ocr_exception_becomes_no_evidence(self):
        task = Mock()
        task.ocr.side_effect = RuntimeError("ocr unavailable")
        view = FrameView(np.zeros((1080, 1920, 3), dtype=np.uint8), task)
        self.assertEqual(view.locate(vision.HEADER), ())


class TestHotelVision(unittest.TestCase):
    def test_parse_progress_requires_counter_and_label(self):
        self.assertEqual(vision.parse_progress(("辉煌岁月层级", "进度", "2/5")), (2, 5))
        self.assertEqual(vision.parse_progress(("辉煌岁月层级", "进度2/5")), (2, 5))
        self.assertIsNone(vision.parse_progress(("进度", "2/5")))
        self.assertIsNone(vision.parse_progress(("辉煌岁月层级", "2/5")))
        self.assertIsNone(vision.parse_progress(("辉煌岁月层级", "1/3", "2/3")))
        self.assertIsNone(vision.parse_progress(("辉煌岁月层级", "4/3")))

    def test_target_tier_mapping(self):
        self.assertEqual(vision.target_tier("lowest", None), "I")
        self.assertEqual(vision.target_tier("highest", "IV"), "IV")
        self.assertEqual(vision.target_tier("highest_minus_1", "IV", 1), "III")
        self.assertEqual(vision.target_tier("highest_minus_1", "I", 1), "I")
        self.assertIsNone(vision.target_tier("highest", None))
        self.assertIsNone(vision.target_tier("highest_minus_1", "IV", 0))
        self.assertIsNone(vision.target_tier("other", "IV"))

    def test_door_direction_tiers(self):
        self.assertEqual(vision.door_direction(960), ("w", "靠近战斗门"))
        self.assertEqual(vision.door_direction(1050), ("w", "靠近战斗门"))
        self.assertEqual(vision.door_direction(1051), ("right_small", "对准战斗门"))
        self.assertEqual(vision.door_direction(1260), ("right_small", "对准战斗门"))
        self.assertEqual(vision.door_direction(1261), ("right", "对准战斗门"))
        self.assertEqual(vision.door_direction(659), ("left", "对准战斗门"))
        self.assertEqual(vision.door_direction(700), ("left_small", "对准战斗门"))

    def test_door_target_prefers_unambiguous_nearest(self):
        view = StubView(locs={vision.DOOR_SEARCH: (
            OcrWord("战斗", 800, 300, 80, 30),       # centre 840, offset 120
            OcrWord("精英战斗", 1135, 300, 90, 30),  # centre 1180, offset 220
        )})
        self.assertEqual(vision.door_target(view), (840, 315))
        ambiguous = StubView(locs={vision.DOOR_SEARCH: (
            OcrWord("战斗", 860, 300, 80, 30),       # centre 900, offset 60
            OcrWord("战斗", 970, 300, 80, 30),       # centre 1010, offset 50
        )})
        self.assertIsNone(vision.door_target(ambiguous))

    def test_room_evidence_reads_hard_and_easy_tiers(self):
        hard = room_view(2, 4, "III")
        self.assertEqual(vision.room_evidence(hard), ((2, 4), "III"))
        easy = room_view(1, 3, "I")
        self.assertEqual(vision.room_evidence(easy), ((1, 3), "I"))
        partial = room_view(1, 3, "I")
        partial.texts[vision.ROOM_HUD_LINE] = "难度I"
        self.assertEqual(vision.room_evidence(partial), ((1, 3), None))

    def test_room_prompt_requires_explicit_text_and_remaining_rooms(self):
        view = room_view(1, 3)
        self.assertTrue(vision.room_prompt(view, (1, 3)))
        self.assertFalse(vision.room_prompt(view, (3, 3)))
        self.assertFalse(vision.room_prompt(view, None))
        view.texts[vision.ROOM_PROMPT] = "选择一扇门"
        self.assertFalse(vision.room_prompt(view, (1, 3)))

    def test_registration_selects_lowest_and_confirms_when_ready(self):
        view = registration_view(selected="II")
        action = vision.registration_action(view, mode="lowest")
        self.assertEqual(
            (action.kind, action.label, action.point, action.tier),
            ("click", "选择难度 I", (116, 959), "I"),
        )
        selected = registration_view(selected="I")
        action = vision.registration_action(selected, mode="lowest")
        self.assertEqual(
            (action.kind, action.label, action.point, action.tier),
            ("click", "登记入住难度I", (1518, 988), "I"),
        )
        self.assertEqual(
            vision.registration_action(
                registration_view(selected="I", available=("I",)), mode="highest").label,
            "登记入住难度I",
        )
        self.assertIsNone(vision.registration_action(
            registration_view(selected="II"), mode="highest_minus_1", offset=0))
        self.assertIsNone(vision.registration_action(
            registration_view(selected="II"), mode="unknown_mode"))

    def test_registration_requires_bright_slots_and_button_wings(self):
        dark_locked = registration_view(
            available=("I", "II", "III"), selected="III", mode_frame=slot_frame(("I", "II")),
        )
        # III has an OCR word but its slot is dark in the frame, so only I/II
        # are confirmed and "难度III" is no longer a valid selected value.
        self.assertIsNone(vision.registration_action(dark_locked, mode="lowest"))
        dim_wing = registration_view(selected="I")
        dim_wing.frame[969:994, 1510:1575] = 0
        self.assertIsNone(vision.registration_action(dim_wing, mode="lowest"))
        wrong_button = registration_view(selected="I")
        wrong_button.texts[vision.REGISTER_BUTTON] = "登记"
        self.assertIsNone(vision.registration_action(wrong_button, mode="lowest"))

    def test_entry_actions(self):
        interaction = StubView(texts={
            vision.INTERACTION: vision.HOTEL, vision.INTERACTION_KEY: "F",
        })
        self.assertEqual(
            vision.entry_action(interaction),
            vision.HotelAction("press", "进入希尔伯特旅馆", key="f"),
        )
        battle = StubView(texts={
            vision.INTERACTION: "开启战斗", vision.INTERACTION_KEY: "F",
        })
        self.assertEqual(vision.entry_action(battle).kind, "stop")

        event = StubView(texts={
            vision.EVENT_TITLE: "城中大事", vision.EVENT_HOTEL: vision.HOTEL,
            vision.EVENT_GO: "前往",
        })
        action = vision.entry_action(event)
        self.assertEqual((action.kind, action.point), ("click", (1650, 989)))

        event_list = StubView(
            texts={vision.EVENT_TITLE: "城中大事"},
            locs={vision.EVENT_LIST: (OcrWord(vision.HOTEL, 170, 390, 80, 24),)},
        )
        action = vision.entry_action(event_list)
        self.assertEqual((action.kind, action.point), ("click", (210, 402)))

        city_menu = StubView(texts={
            vision.MENU_EVENTS: "城中大事", vision.MENU_ROAM: "城中动向",
        })
        self.assertEqual(vision.entry_action(city_menu).point, (449, 482))
        hud = StubView()
        action = vision.entry_action(
            hud, hit=lambda key, *a, **k: key in ("menu_anchor", "hud_h", "hud_tab"),
        )
        self.assertEqual((action.kind, action.key), ("press", "esc"))
        self.assertIsNone(vision.entry_action(StubView()))

    def test_special_pages_stop_without_proposing_input(self):
        self.assertIn("住宿激励", vision.special_stop(StubView(texts={
            vision.MODAL_TITLE: "住宿激励",
        })))
        self.assertIn("战斗失败", vision.special_stop(StubView(texts={
            vision.FAILURE_TITLE: "战斗失败",
        })))
        self.assertIn("住宿中止", vision.special_stop(StubView(texts={
            vision.SUMMARY_TITLE: "住宿中止",
        })))
        self.assertIn("纪念品选择", vision.special_stop(StubView(texts={
            vision.ROOM_TITLE: "纪念品选择",
        })))
        self.assertIn("商店", vision.special_stop(StubView(texts={
            vision.ROOM_TITLE: "商店", vision.SHOP_BUY: "购买",
        })))
        self.assertIsNone(vision.special_stop(room_view(1, 3, "I")))


class FakeSession:
    def __init__(self):
        self.time = 0.0
        self.actions = []
        self.logs = []
        self.saved = []
        self.task = Mock()

    def now(self):
        return self.time

    def sleep(self, seconds):
        self.time += max(0.0, float(seconds))

    def screen(self):
        return np.zeros((1080, 1920, 3), dtype=np.uint8)

    def click(self, x, y):
        self.actions.append(("click", x, y))

    def press(self, key):
        self.actions.append(("press", key))

    def key_down(self, key):
        self.actions.append(("down", key))

    def key_up(self, key):
        self.actions.append(("up", key))

    def log(self, message):
        self.logs.append(message)

    def save(self, frame, tag):
        self.saved.append(tag)

    def _ensure_running(self):
        pass


def _clicks(session):
    return [action for action in session.actions if action[0] == "click"]


class TestHotelEngine(unittest.TestCase):
    def fake_turn(self, task, session, guard, direction, feature="旅馆"):
        guard()
        session.actions.append(("turn", direction))

    def test_full_entry_flow_walks_rooms_and_stops_before_battle(self):
        session = FakeSession()

        def reader(frame):
            clicks = len(_clicks(session))
            if clicks == 0:
                return StubView(texts={
                    vision.MENU_EVENTS: "城中大事", vision.MENU_ROAM: "城中动向",
                })
            if clicks == 1:
                return StubView(texts={
                    vision.EVENT_TITLE: "城中大事", vision.EVENT_HOTEL: vision.HOTEL,
                    vision.EVENT_GO: "前往",
                })
            if clicks == 2:
                return StubView(texts={
                    vision.HEADER: vision.HOTEL,
                    vision.HOTEL_LAYER_ENTRY: vision.LAYER,
                    vision.WEEKLY_REWARD: "每周报酬",
                })
            if clicks == 3:
                return registration_view(selected="II")
            if clicks == 4:
                return registration_view(selected="I")
            downs = sum(1 for a in session.actions if a == ("down", "w"))
            ups = sum(1 for a in session.actions if a == ("up", "w"))
            turns = sum(1 for a in session.actions if a[0] == "turn")
            if downs == 0:
                return room_view(1, 3, "I", doors=(940,))
            if downs == 1:
                if ups == 0:
                    return room_view(2, 3, "I", doors=(1250,))
                if turns == 0:
                    return room_view(2, 3, "I", doors=(1250,))
                return room_view(2, 3, "I", doors=(960,))
            return room_view(3, 3, "I", prompt=False, start=True)

        engine = HotelEngine(session, mode="lowest", reader=reader, hit_factory=lambda f: None)
        with patch.object(hotel_engine, "turn_view", side_effect=self.fake_turn):
            result = engine.run()
        self.assertFalse(result.ok)
        self.assertEqual(result.message, HotelEngine.BATTLE_MESSAGE)
        self.assertEqual(result.rooms, ((1, 3), (2, 3), (3, 3)))
        clicks = _clicks(session)
        self.assertEqual([c[1:] for c in clicks], [
            (449, 482), (1650, 989), (1235, 981), (116, 959), (1518, 988),
        ])
        self.assertEqual([a for a in session.actions if a[0] == "turn"],
                         [("turn", "right_small")])
        self.assertEqual(sum(a == ("down", "w") for a in session.actions), 2)
        self.assertEqual(sum(a == ("up", "w") for a in session.actions), 2)
        self.assertEqual([a for a in session.actions if a[0] == "press"], [])
        self.assertEqual(session.actions[-1], ("up", "w"))
        self.assertIn("stop", session.saved)

    def test_unknown_doors_are_searched_a_bounded_number_of_times(self):
        session = FakeSession()

        def reader(frame):
            return room_view(1, 3, "I", doors=())

        engine = HotelEngine(session, reader=reader, hit_factory=lambda f: None)
        with patch.object(hotel_engine, "turn_view", side_effect=self.fake_turn):
            result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("转向寻找战斗门超过上限", result.message)
        turns = [a for a in session.actions if a[0] == "turn"]
        self.assertEqual(len(turns), vision_hotel_max_seek_turns())
        self.assertTrue(all(a == ("turn", "right_small") for a in turns))
        self.assertEqual(result.actions, vision_hotel_max_seek_turns())

    def test_starting_inside_room_without_known_highest_tier_stops(self):
        session = FakeSession()
        engine = HotelEngine(
            session, mode="highest",
            reader=lambda frame: room_view(1, 3, "III", doors=(960,)),
        )
        result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("无法核实最高已解锁难度", result.message)
        self.assertEqual(session.actions, [])

    def test_wrong_difficulty_stops_without_any_input(self):
        session = FakeSession()
        engine = HotelEngine(
            session, mode="lowest",
            reader=lambda frame: room_view(1, 3, "II", doors=(960,)),
        )
        result = engine.run()
        self.assertIn("与目标难度 I 不符", result.message)
        self.assertEqual(session.actions, [])

    def test_conflicting_room_counter_stops(self):
        session = FakeSession()

        def reader(frame):
            if any(a[0] == "turn" for a in session.actions):
                return room_view(1, 3, "I", doors=())
            return room_view(2, 3, "I", doors=())

        engine = HotelEngine(session, reader=reader, hit_factory=lambda f: None)
        with patch.object(hotel_engine, "turn_view", side_effect=self.fake_turn):
            result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("与已确认进度不符", result.message)
        self.assertEqual([a for a in session.actions if a[0] == "turn"], [("turn", "right_small")])

    def test_special_page_stops_before_any_input_and_saves_frame(self):
        session = FakeSession()
        engine = HotelEngine(
            session,
            reader=lambda frame: StubView(texts={vision.ROOM_TITLE: "礼宾卡选择"}),
        )
        result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("礼宾卡选择", result.message)
        self.assertEqual(session.actions, [])
        self.assertEqual(session.saved, ["stop"])

    def test_unstable_actions_never_execute(self):
        session = FakeSession()
        counter = {"n": 0}

        def reader(frame):
            counter["n"] += 1
            if counter["n"] % 2:
                return StubView(texts={
                    vision.MENU_EVENTS: "城中大事", vision.MENU_ROAM: "城中动向",
                })
            return StubView(texts={
                vision.EVENT_TITLE: "城中大事", vision.EVENT_HOTEL: vision.HOTEL,
                vision.EVENT_GO: "前往",
            })

        engine = HotelEngine(session, reader=reader, hit_factory=lambda f: None)
        result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("未确认同一旅馆操作", result.message)
        self.assertEqual(session.actions, [])

    def test_walk_releases_w_and_respects_early_stop(self):
        session = FakeSession()
        counter = {"n": 0}

        def reader(frame):
            counter["n"] += 1
            if counter["n"] <= 2:
                return room_view(1, 3, "I", doors=(960,))
            return room_view(1, 3, "I", doors=(), prompt=False)

        engine = HotelEngine(session, reader=reader, hit_factory=lambda f: None)
        result = engine.run()
        self.assertFalse(result.ok)
        # The hold released after one 0.08s poll, not after the 1.6s limit.
        self.assertEqual(session.actions, [("down", "w"), ("up", "w")])
        self.assertEqual(result.actions, 1)
        self.assertIn("未识别到可执行的旅馆操作", result.message)

    def test_walk_saves_frame_when_special_page_appears(self):
        session = FakeSession()
        counter = {"n": 0}

        def reader(frame):
            counter["n"] += 1
            if counter["n"] <= 2:
                return room_view(1, 3, "I", doors=(960,))
            return StubView(texts={vision.MODAL_TITLE: "住宿激励"})

        engine = HotelEngine(session, reader=reader, hit_factory=lambda f: None)
        result = engine.run()
        self.assertFalse(result.ok)
        self.assertIn("住宿激励", result.message)
        self.assertEqual(session.actions, [("down", "w"), ("up", "w")])
        self.assertEqual(session.saved, ["stop"])


class TestAutoHotelTask(unittest.TestCase):
    def make_task(self):
        from src.tasks.AutoHotelTask import AutoHotelTask

        task = AutoHotelTask(Mock(), None)
        task.config = dict(task.default_config)
        task.info_set = Mock()
        task.log_info = Mock()
        task.log_warning = Mock()
        return task

    def test_defaults_validation_and_icon(self):
        from src.task_icons import task_icon

        task = self.make_task()
        self.assertEqual(task.default_config, {"Difficulty": "Lowest", "Tier Offset": 1})
        self.assertEqual(
            task.config_type["Difficulty"]["options"],
            ["Lowest", "Highest", "One Below Highest"],
        )
        self.assertEqual(task.icon, task_icon("hotel"))
        self.assertTrue(task.icon.endswith("hotel.svg"))
        for value in ("Lowest", "Highest", "One Below Highest"):
            self.assertIsNone(task.validate_config("Difficulty", value))
        for offset in (1, 2, 3, 4):
            self.assertIsNone(task.validate_config("Tier Offset", offset))
        for value in ("lowest", "Turbo", None):
            self.assertIsNotNone(task.validate_config("Difficulty", value))
        for value in (0, 5, -1, True, "2", 1.5):
            self.assertIsNotNone(task.validate_config("Tier Offset", value))

    def test_run_maps_difficulty_and_reports_stopped_result(self):
        from src.hotel.engine import HotelResult

        task = self.make_task()
        task.config.update({"Difficulty": "One Below Highest", "Tier Offset": 2})
        result = HotelResult(False, "已到战斗入口，已停止。", ((1, 3),), 7)
        with patch("src.tasks.AutoHotelTask.HotelSession") as session_cls, \
                patch("src.tasks.AutoHotelTask.HotelEngine") as engine_cls, \
                patch("src.tasks.AutoHotelTask.record_diagnostic") as diagnostic:
            engine_cls.return_value.run.return_value = result
            self.assertFalse(task.run())
        session_cls.assert_called_once_with(task)
        engine_cls.assert_called_once_with(
            session_cls.return_value, mode="highest_minus_1", offset=2,
        )
        session_cls.return_value.close.assert_called_once()
        task.info_set.assert_called_once_with("Task Result", "已到战斗入口，已停止。")
        task.log_warning.assert_called_once_with("已到战斗入口，已停止。", notify=True)
        task.log_info.assert_not_called()
        self.assertEqual(diagnostic.call_args.kwargs["outcome"], "stopped")
        self.assertFalse(diagnostic.call_args.kwargs["result"])
        self.assertEqual(diagnostic.call_args.kwargs["rooms"], [(1, 3)])

    def test_invalid_config_stops_before_constructing_session(self):
        task = self.make_task()
        task.config["Tier Offset"] = 9
        with patch("src.tasks.AutoHotelTask.HotelSession") as session_cls, \
                patch("src.tasks.AutoHotelTask.record_diagnostic"):
            self.assertFalse(task.run())
        session_cls.assert_not_called()
        task.log_warning.assert_called_once_with(
            "Tier Offset must be an integer from 1 to 4.", notify=True,
        )

    def test_unexpected_exception_releases_session_and_does_not_leak_detail(self):
        task = self.make_task()
        with patch("src.tasks.AutoHotelTask.HotelSession") as session_cls, \
                patch("src.tasks.AutoHotelTask.HotelEngine") as engine_cls, \
                patch("src.tasks.AutoHotelTask.record_diagnostic") as diagnostic, \
                patch("src.tasks.AutoHotelTask.logger") as logger:
            engine_cls.return_value.run.side_effect = RuntimeError("secret detail")
            self.assertFalse(task.run())
        session_cls.return_value.close.assert_called_once()
        logger.exception.assert_called_once()
        message = task.info_set.call_args.args[1]
        self.assertIn("RuntimeError", message)
        self.assertNotIn("secret detail", message)
        self.assertEqual(diagnostic.call_args.kwargs["error_type"], "RuntimeError")
        self.assertEqual(diagnostic.call_args.kwargs["outcome"], "unexpected_error")

    def test_cancellation_is_reraised_and_session_is_closed(self):
        from ok.task.exceptions import TaskDisabledException

        task = self.make_task()
        with patch("src.tasks.AutoHotelTask.HotelSession") as session_cls, \
                patch("src.tasks.AutoHotelTask.HotelEngine") as engine_cls, \
                patch("src.tasks.AutoHotelTask.record_diagnostic"):
            engine_cls.return_value.run.side_effect = TaskDisabledException()
            with self.assertRaises(TaskDisabledException):
                task.run()
        session_cls.return_value.close.assert_called_once()


def vision_hotel_max_seek_turns():
    return hotel_engine.MAX_SEEK_TURNS


if __name__ == "__main__":
    unittest.main()
