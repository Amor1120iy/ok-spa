import math
import time

from ok import Logger
from src.diagnostic_log import record_diagnostic
from src.task_diagnostics import describe_box, record_poll
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard

logger = Logger.get_logger(__name__)

# 由 ok_templates/0.png（1920x1080）的标注导出到 assets/templates，名称保持与 COCO 分类一致。
# 「线索1」「线索2」「线索3」只是同一类线索图标的三个外观样本，并不是三种不同的线索；
# 每次画面上可以出现任意数量，命中的外观样本由 deduplicate_clue_boxes 合并。
CLUE_INTERFACE_TEMPLATE = "线索收集界面"
CLUE_TEMPLATES = ("线索1", "线索2", "线索3")

# 同一线索会被多个外观模板命中；归一化中心相距很近或检测框高度重叠时视为同一个线索。
SAME_CLUE_CENTER_DISTANCE = 0.025
SAME_CLUE_IOU = 0.3
# 点击后图标可能还会停留一会儿：期间先跳过它去点其它线索；若它一直没消失，超时后允许重试。
SAME_CLUE_REARM_SECONDS = 5.0


def _center(box):
    return box.x + box.width / 2, box.y + box.height / 2


def _intersection_over_union(first, second):
    left = max(first.x, second.x)
    top = max(first.y, second.y)
    right = min(first.x + first.width, second.x + second.width)
    bottom = min(first.y + first.height, second.y + second.height)
    if right <= left or bottom <= top:
        return 0.0
    intersection = (right - left) * (bottom - top)
    union = first.width * first.height + second.width * second.height - intersection
    return intersection / union if union > 0 else 0.0


def is_same_clue(first, second, frame_width, frame_height):
    """判断两个检测框是否指向画面上的同一个线索图标。"""
    if _intersection_over_union(first, second) >= SAME_CLUE_IOU:
        return True
    first_x, first_y = _center(first)
    second_x, second_y = _center(second)
    distance = math.hypot(
        (first_x - second_x) / frame_width,
        (first_y - second_y) / frame_height,
    )
    return distance <= SAME_CLUE_CENTER_DISTANCE


def deduplicate_clue_boxes(candidates, frame_width, frame_height):
    """合并多个模板对同一线索的重复命中，并返回按置信度排序的独立线索。"""
    ordered = sorted(
        candidates,
        key=lambda box: (-float(box.confidence), box.y, box.x),
    )
    unique = []
    for candidate in ordered:
        if any(is_same_clue(candidate, kept, frame_width, frame_height) for kept in unique):
            continue
        unique.append(candidate)
    return unique


class AutoCollectCluesTask(ForegroundGuard, GameTriggerTask):
    """Trigger task: collect every clue visible on the clue-collection screen."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Collect Clues"
        self.description = (
            "Automatically click visible clue markers only while the clue-collection screen is detected "
            "and the game window is foreground."
        )
        # 线索图标可能短暂停留，半秒检查一次；点击后进入冷却，避免连点。
        self.trigger_interval = 0.5
        self._last_click_at = 0.0
        # 近期点击过的线索中心（按画面宽高归一化）及点击时间；不限制画面上可见线索的总数。
        self._recent_clicks = []
        self.default_config.update({
            "_enabled": True,
            "Match Threshold": 0.8,
            "Click Cooldown (s)": 1.0,
        })
        self.config_description.update({
            "Match Threshold": (
                "Minimum template-matching confidence (0-1) required to accept the clue-collection screen "
                "and clue markers."
            ),
            "Click Cooldown (s)": "Minimum seconds between two automatic clue clicks.",
        })

    def validate_config(self, key, value):
        if key == "Match Threshold":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Match Threshold must be a number between 0 and 1."
            if not 0 <= value <= 1:
                return "Match Threshold must be between 0 and 1."
            return None
        if key == "Click Cooldown (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Click Cooldown must be a number between 0 and 60 seconds."
            if not 0 <= value <= 60:
                return "Click Cooldown must be between 0 and 60 seconds."
            return None
        return None

    def _find_all_clues(self, frame, threshold):
        """在整帧内找出全部线索实例，并合并多个模板对同一图标的重复命中。"""
        frame_height, frame_width = frame.shape[:2]
        candidates = []
        for template in CLUE_TEMPLATES:
            # 每个模板都搜完整画面且不限制命中数量：线索可能在任意位置，数量也可能多于三个。
            candidates.extend(
                self.find_feature(
                    template,
                    threshold=threshold,
                    frame=frame,
                    x=0,
                    y=0,
                    to_x=1,
                    to_y=1,
                    limit=0,
                )
            )
        return deduplicate_clue_boxes(candidates, frame_width, frame_height)

    def _was_recently_clicked(self, box, frame_width, frame_height):
        center_x, center_y = _center(box)
        center_x /= frame_width
        center_y /= frame_height
        for clicked_x, clicked_y, _ in self._recent_clicks:
            if math.hypot(center_x - clicked_x, center_y - clicked_y) <= SAME_CLUE_CENTER_DISTANCE:
                return True
        return False

    def run(self):
        # 点击后线索可能还在淡出或等待响应，冷却期内不重复点击。
        cooldown = float(self.config.get("Click Cooldown (s)", 1.0))
        now = time.monotonic()
        if now - self._last_click_at < cooldown:
            record_poll(
                self, "cooldown",
                remaining=round(cooldown - (now - self._last_click_at), 3),
            )
            return False
        # 只在前台输入：后台游戏等待用户呼出窗口，避免抢焦点或误点。
        if not self._is_foreground():
            record_poll(self, "not_foreground")
            return False

        frame = self.executor.frame
        if frame is None:
            record_poll(self, "no_frame")
            return False

        threshold = float(self.config.get("Match Threshold", 0.8))
        # 先在整帧确认「线索收集」界面标记；同一帧找不到标记就绝不搜索线索或点击。
        interface_box = self.find_one(
            CLUE_INTERFACE_TEMPLATE,
            threshold=threshold,
            frame=frame,
            x=0,
            y=0,
            to_x=1,
            to_y=1,
        )
        if not interface_box:
            # 已离开线索收集界面，清空记忆；下次进入时同一个位置的新线索仍可点击。
            self._recent_clicks.clear()
            record_poll(self, "interface_miss", interval=1.0, threshold=threshold)
            return False

        frame_height, frame_width = frame.shape[:2]
        boxes = self._find_all_clues(frame, threshold)
        if not boxes:
            # 当前界面没有可见线索（或都已收集完），无需点击，也忘掉上一批已消失的图标。
            self._recent_clicks.clear()
            record_poll(
                self, "no_clues", interval=1.0, threshold=threshold,
                interface_box=describe_box(interface_box),
            )
            return False

        now = time.monotonic()
        self._recent_clicks = [
            clicked
            for clicked in self._recent_clicks
            if now - clicked[2] < SAME_CLUE_REARM_SECONDS
        ]
        # 即使上一次点击的图标还在淡出，也先跳过它，点击其它尚未处理的线索。
        available = [
            box
            for box in boxes
            if not self._was_recently_clicked(box, frame_width, frame_height)
        ]
        if not available:
            record_poll(
                self, "all_recent", interval=0.5,
                visible=len(boxes), recently_clicked=len(self._recent_clicks),
            )
            return False

        box = available[0]
        record_diagnostic(
            self, "match",
            visible=len(boxes), available=len(available),
            interface_box=describe_box(interface_box), box=describe_box(box),
        )
        logger.info(
            f"{len(boxes)} unique clue(s) visible on clue-collection screen "
            f"(interface conf={interface_box.confidence:.2f}): next={box} conf={box.confidence:.2f}"
        )
        if not self._is_foreground():  # 匹配期间切到其他窗口则丢弃结果。
            record_poll(
                self, "focus_lost_after_match",
                box=describe_box(box), visible=len(boxes),
            )
            return False  # 不计入冷却，也不记录本次点击。
        # 模板就是线索标记本身，直接点击匹配框中心。
        self.click_box(box, after_sleep=0.1)
        clicked_at = time.monotonic()
        self._last_click_at = clicked_at
        center_x, center_y = _center(box)
        self._recent_clicks.append(
            (center_x / frame_width, center_y / frame_height, clicked_at)
        )
        record_diagnostic(
            self, "clue_clicked",
            box=describe_box(box),
            visible=len(boxes),
            after_sleep=0.1,
        )
        self.info_set("Last Match", f"{box.confidence:.2f}")
        self.log_info(
            f"Clue at ({int(center_x)}, {int(center_y)}) detected "
            f"(confidence {box.confidence:.2f}); clicked it to collect the clue.",
            notify=True,
        )
        return True
