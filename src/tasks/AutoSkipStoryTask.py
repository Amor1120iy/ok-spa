import time

from ok import Logger
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard

logger = Logger.get_logger(__name__)

# 由 ok_templates/coco_annotations.json 的「跳过键」标注导出的模板名。
SKIP_BUTTON_TEMPLATE = "skip_button"
# 原生 16:9 剧情截图新导出的同一按钮；与旧 16:10 模板并列保留。
SKIP_BUTTON_TEMPLATE_16X9 = "skip_button_16x9"


class AutoSkipStoryTask(ForegroundGuard, GameTriggerTask):
    """Trigger task: click the story Skip button when its icon is detected."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Skip Story"
        self.description = (
            "Automatically click the story Skip button when its icon is detected. "
            "Only clicks while the game window is foreground."
        )
        # 剧情跳过按钮可能随时出现，半秒检查一次；只在匹配成功时点击。
        self.trigger_interval = 0.5
        self._last_click_at = 0.0
        self.default_config.update({
            "_enabled": True,
            "Match Threshold": 0.8,
            "Click Cooldown (s)": 1.0,
        })
        self.config_description.update({
            "Match Threshold": "Minimum template-matching confidence (0-1) required to accept the story Skip button.",
            "Click Cooldown (s)": "Minimum seconds between two automatic story Skip clicks.",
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

    def _find_skip_button(self, threshold):
        """Return the best Skip match across the calibrated screen profiles."""
        boxes = []
        for template in (SKIP_BUTTON_TEMPLATE, SKIP_BUTTON_TEMPLATE_16X9):
            box = self.find_one(template, threshold=threshold)
            if box is not None:
                boxes.append(box)
        if not boxes:
            return None
        return max(boxes, key=lambda box: box.confidence)

    def run(self):
        # 点击后按钮可能还在淡出或等待响应，冷却期内不重复点击。
        cooldown = float(self.config.get("Click Cooldown (s)", 1.0))
        if time.monotonic() - self._last_click_at < cooldown:
            return False
        # 只在前台输入：后台游戏等待用户呼出窗口，避免抢焦点或误点。
        if not self._is_foreground():
            return False

        threshold = float(self.config.get("Match Threshold", 0.8))
        # 两个模板都只搜索各自的标注位置附近，不会扩大到全画面。
        box = self._find_skip_button(threshold)
        if not box:
            return False

        logger.info(f"Story Skip button detected: {box} conf={box.confidence:.2f}")
        if not self._is_foreground():  # 匹配期间切到其他窗口则丢弃结果。
            return False  # 不计入冷却。
        # 模板就是跳过按钮本身，直接点击匹配框中心。
        self.click_box(box, after_sleep=0.1)
        self._last_click_at = time.monotonic()
        self.info_set("Last Match", f"{box.confidence:.2f}")
        self.log_info(
            f"Story Skip button detected (confidence {box.confidence:.2f}); clicked it to skip the story.",
            notify=True,
        )
        return True
