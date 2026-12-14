import time

from ok import Logger, TriggerTask

logger = Logger.get_logger(__name__)


class AutoResolveTask(TriggerTask):
    """Trigger task: right-click when the slow-motion '化解' prompt appears."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Resolve"
        self.description = (
            "Right-click automatically when the '化解' prompt appears during an enemy attack."
        )
        # 与自动闪避一起归到任务页的「辅助战斗」分组；组内每个任务各有独立开关。
        self.group_name = "Combat Assist"
        # TriggerTask.should_trigger() uses this as the minimum interval between OCR checks.
        # The slow-motion prompt lasts longer than this, so checks feel immediate without
        # running OCR every scheduler tick.
        self.trigger_interval = 0.2
        self._last_click_at = 0.0
        self.default_config.update({
            "_enabled": True,
            "Prompt Text": ["化解", "Resolve"],
            "Left": 0.2,
            "Top": 0.25,
            "Right": 0.8,
            "Bottom": 0.8,
            "OCR Threshold": 0.5,
            "Click Cooldown (s)": 0.8,
        })
        self.config_description.update({
            "Prompt Text": "OCR text of the resolve prompt. Add or edit entries for other UI languages.",
            "Left": "Relative X (0-1) of the OCR region's top-left corner.",
            "Top": "Relative Y (0-1) of the OCR region's top-left corner.",
            "Right": "Relative X (0-1) of the OCR region's bottom-right corner.",
            "Bottom": "Relative Y (0-1) of the OCR region's bottom-right corner.",
            "OCR Threshold": "Minimum OCR confidence (0-1) required to accept the prompt.",
            "Click Cooldown (s)": "Minimum seconds between two automatic right-clicks.",
        })

    def validate_config(self, key, value):
        if key in ("Left", "Top", "Right", "Bottom"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return f"{key} must be a number between 0 and 1."
            if not 0 <= value <= 1:
                return f"{key} must be between 0 and 1."
            # Config 初始化已有用户配置时会先调用校验，此时 self.config 可能还没赋值
            current = self.config if getattr(self, "config", None) is not None else self.default_config
            if key in ("Left", "Right"):
                left = value if key == "Left" else current.get("Left", 0.2)
                right = value if key == "Right" else current.get("Right", 0.8)
                if left >= right:
                    return "Left must be smaller than Right."
            if key in ("Top", "Bottom"):
                top = value if key == "Top" else current.get("Top", 0.25)
                bottom = value if key == "Bottom" else current.get("Bottom", 0.8)
                if top >= bottom:
                    return "Top must be smaller than Bottom."
            return None
        if key == "Prompt Text":
            if not isinstance(value, list) or not value:
                return "Prompt Text must be a non-empty list of strings."
            if any(not isinstance(text, str) or not text.strip() for text in value):
                return "Prompt Text entries must be non-empty strings."
            return None
        if key == "OCR Threshold":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "OCR Threshold must be a number between 0 and 1."
            if not 0 <= value <= 1:
                return "OCR Threshold must be between 0 and 1."
            return None
        if key == "Click Cooldown (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Click Cooldown must be a number between 0 and 10 seconds."
            if not 0 <= value <= 10:
                return "Click Cooldown must be between 0 and 10 seconds."
            return None
        return None

    def _is_foreground(self):
        """Only right-click while the game window is active (Pynput/PyDirect send real input)."""
        hwnd_window = getattr(self, "hwnd", None)
        if hwnd_window is None:
            return True
        try:
            return bool(hwnd_window.is_foreground())
        except Exception:
            return False

    def run(self):
        # Avoid repeated right-clicks while the prompt is still fading out after a successful click.
        cooldown = float(self.config.get("Click Cooldown (s)", 0.8))
        if time.monotonic() - self._last_click_at < cooldown:
            return False
        # Foreground-only input: skip when the game is not the active window.
        if not self._is_foreground():
            return False

        left = float(self.config.get("Left", 0.2))
        top = float(self.config.get("Top", 0.25))
        right = float(self.config.get("Right", 0.8))
        bottom = float(self.config.get("Bottom", 0.8))
        threshold = float(self.config.get("OCR Threshold", 0.5))
        matches = self.config.get("Prompt Text", ["化解", "Resolve"])

        boxes = self.ocr(left, top, right, bottom, match=matches, threshold=threshold)
        if not boxes:
            return False

        box = boxes[0]
        logger.info(f"Resolve prompt detected: {box.name} conf={box.confidence:.2f} at {box}")
        self.info_set("Last Prompt", box.name)
        self._last_click_at = time.monotonic()
        # Click at the center of the recognized prompt text; the game listens for the right
        # mouse button during the slow-motion window.
        self.right_click(box.x + box.width / 2, box.y + box.height / 2, after_sleep=0.05)
        self.log_info(f"Resolve prompt detected ({box.name}); right-clicked to counter.", notify=True)
        return True
