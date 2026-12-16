import time

from ok import Logger
from src.diagnostic_log import record_diagnostic
from src.task_diagnostics import describe_box, record_poll
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard

logger = Logger.get_logger(__name__)

# 由 ok_templates/coco_annotations.json 的「跳过键」标注导出的模板名。
SKIP_BUTTON_TEMPLATE = "skip_button"
# 原生 16:9 剧情截图新导出的同一按钮；与旧 16:10 模板并列保留。
SKIP_BUTTON_TEMPLATE_16X9 = "skip_button_16x9"
# 点击第一次跳过按钮后出现的“剧情梗概”确认窗口，识别其中的“跳过剧情”按钮。
SKIP_STORY_CONFIRM_BUTTON_TEMPLATE = "skip_story_confirm_button"


class AutoSkipStoryTask(ForegroundGuard, GameTriggerTask):
    """Trigger task: click the story Skip button when its icon is detected."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Skip Story"
        self.description = (
            "Automatically click the story Skip button when its icon is detected. "
            "Only clicks while the game window is foreground."
        )
        # 连续对话会很快切换分幕，缩短轮询间隔以尽快发现重新出现的跳过按钮。
        self.trigger_interval = 0.15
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

    def _find_confirm_button(self, threshold):
        """Return the second-step 'Skip Story' button in the synopsis dialog."""
        return self.find_one(SKIP_STORY_CONFIRM_BUTTON_TEMPLATE, threshold=threshold)

    def run(self):
        # 点击后按钮可能还在淡出或等待响应，冷却期内不重复点击。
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

        threshold = float(self.config.get("Match Threshold", 0.8))
        # 确认弹窗出现时优先点其中的“跳过剧情”，避免继续点击被遮挡的首次跳过按钮。
        box = self._find_confirm_button(threshold)
        confirm = box is not None
        if not confirm:
            box = self._find_skip_button(threshold)
        if not box:
            record_poll(self, "no_match", interval=1.0, threshold=threshold)
            return False

        stage = "confirmation button" if confirm else "button"
        record_diagnostic(self, "match", stage=stage, box=describe_box(box))
        logger.info(f"Story Skip {stage} detected: {box} conf={box.confidence:.2f}")
        if not self._is_foreground():  # 匹配期间切到其他窗口则丢弃结果。
            record_poll(self, "focus_lost_after_match", stage=stage, box=describe_box(box))
            return False  # 不计入冷却。
        # 模板就是跳过按钮本身，直接点击匹配框中心。点击后移开光标，
        # 避免悬停高亮改变按钮外观，导致下一幕或确认阶段无法再次匹配。
        self.click_box(box, after_sleep=0.1, move_back=True)
        clicked_at = time.monotonic()
        self._last_click_at = clicked_at
        record_diagnostic(
            self, "skip_clicked",
            stage=stage,
            box=describe_box(box),
            after_sleep=0.1,
            move_back=True,
        )
        self.info_set("Last Match", f"{box.confidence:.2f}")
        if confirm:
            self.log_info(
                f"Story skip confirmation button detected (confidence {box.confidence:.2f}); "
                "clicked it to confirm skipping the story.",
                notify=True,
            )
        else:
            self.log_info(
                f"Story Skip button detected (confidence {box.confidence:.2f}); clicked it to skip the story.",
                notify=True,
            )
        return True
