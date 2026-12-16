import time

from ok import Logger
from src.tasks.GameTriggerTask import GameTriggerTask
from src.tasks.foreground import ForegroundGuard

logger = Logger.get_logger(__name__)

# 由 ok_templates/coco_annotations.json 标注、generate_templates 导出的模板名。
LOGIN_TEMPLATE = "login_title"
# 登录截图里底部「CLICK TO START」提示的中心（1920x1080 的 957,761），相对整幅画面。
LOGIN_CLICK_POINT = (0.5, 0.705)


class AutoLoginTask(ForegroundGuard, GameTriggerTask):
    """Trigger task: click the screen when the game login screen appears."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Login"
        self.description = (
            "Click the screen automatically when the game login screen is detected after launch."
        )
        # 登录界面是静态画面，1 秒轮询一次即可；不占用 OCR，只做一次模板匹配。
        self.trigger_interval = 1.0
        self._last_click_at = 0.0
        self.default_config.update({
            "_enabled": True,
            "Match Threshold": 0.8,
            "Click Cooldown (s)": 10,
        })
        self.config_description.update({
            "Match Threshold": "Minimum template-matching confidence (0-1) required to accept the login screen.",
            "Click Cooldown (s)": "Minimum seconds between two automatic login clicks.",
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

    def run(self):
        # 点击后登录界面可能还要停留片刻，冷却期内不重复点击。
        cooldown = float(self.config.get("Click Cooldown (s)", 10))
        if time.monotonic() - self._last_click_at < cooldown:
            return False
        # 只在前台输入：后台游戏等待用户呼出窗口，避免抢焦点或误点。
        if not self._is_foreground():
            return False

        threshold = float(self.config.get("Match Threshold", 0.8))
        box = self.find_one(LOGIN_TEMPLATE, threshold=threshold)
        if not box:
            return False

        logger.info(f"Login screen detected: {box} conf={box.confidence:.2f}")
        if not self._is_foreground():  # 匹配期间切到其他窗口则丢弃结果。
            return False  # 不计入冷却。
        # 用户提供的登录界面截图：点一下底部的「CLICK TO START」即可进入游戏。
        self.click_relative(*LOGIN_CLICK_POINT, after_sleep=0.1)
        self._last_click_at = time.monotonic()
        self.info_set("Last Match", f"{box.confidence:.2f}")
        self.log_info(
            f"Login screen detected (confidence {box.confidence:.2f}); clicked the screen to enter the game.",
            notify=True,
        )
        return True
