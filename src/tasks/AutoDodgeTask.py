import time

from ok import Logger, TriggerTask
from ok.task.task import VALID_NAMED_KEYS

logger = Logger.get_logger(__name__)


class AutoDodgeTask(TriggerTask):
    """Trigger task: press Shift when the slow-motion '闪避' prompt appears."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Auto Dodge"
        self.description = (
            "Press Shift automatically when the '闪避' dodge prompt appears during an enemy attack."
        )
        # 与自动化解一起归到任务页的「辅助战斗」分组；组内每个任务各有独立开关。
        self.group_name = "Combat Assist"
        # Same 0.2s OCR cadence as AutoResolveTask; the slow-motion dodge prompt lasts longer.
        self.trigger_interval = 0.2
        self._last_press_at = 0.0
        self.default_config.update({
            "_enabled": True,
            "Prompt Text": ["闪避", "Dodge"],
            "Dodge Key": "shift",
            "Key Hold (s)": 0.05,
            "Left": 0.2,
            "Top": 0.25,
            "Right": 0.8,
            "Bottom": 0.8,
            "OCR Threshold": 0.5,
            "Press Cooldown (s)": 0.8,
        })
        self.config_description.update({
            "Prompt Text": "OCR text of the dodge prompt. Add or edit entries for other UI languages.",
            "Dodge Key": "Key to press when the dodge prompt appears (default: shift).",
            "Key Hold (s)": "How long to hold the key down, in seconds.",
            "Left": "Relative X (0-1) of the OCR region's top-left corner.",
            "Top": "Relative Y (0-1) of the OCR region's top-left corner.",
            "Right": "Relative X (0-1) of the OCR region's bottom-right corner.",
            "Bottom": "Relative Y (0-1) of the OCR region's bottom-right corner.",
            "OCR Threshold": "Minimum OCR confidence (0-1) required to accept the prompt.",
            "Press Cooldown (s)": "Minimum seconds between two automatic key presses.",
        })

    def validate_config(self, key, value):
        if key in ("Left", "Top", "Right", "Bottom"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return f"{key} must be a number between 0 and 1."
            if not 0 <= value <= 1:
                return f"{key} must be between 0 and 1."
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
        if key == "Press Cooldown (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Press Cooldown must be a number between 0 and 10 seconds."
            if not 0 <= value <= 10:
                return "Press Cooldown must be between 0 and 10 seconds."
            return None
        if key == "Key Hold (s)":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return "Key Hold must be a number between 0 and 1 seconds."
            if not 0 <= value <= 1:
                return "Key Hold must be between 0 and 1 seconds."
            return None
        if key == "Dodge Key":
            if not isinstance(value, str) or not value.strip():
                return "Dodge Key must be a non-empty key name."
            normalized = value.strip().lower()
            if len(normalized) != 1 and normalized not in VALID_NAMED_KEYS:
                return "Dodge Key must be a single character or a supported key name (e.g. shift)."
            return None
        return None

    def _is_foreground(self):
        """Only press keys while the game window is active (Pynput/PyDirect send real input)."""
        hwnd_window = getattr(self, "hwnd", None)
        if hwnd_window is None:
            return True
        try:
            return bool(hwnd_window.is_foreground())
        except Exception:
            return False

    def run(self):
        # Avoid repeated Shift presses while the prompt is still fading out after a dodge.
        cooldown = float(self.config.get("Press Cooldown (s)", 0.8))
        if time.monotonic() - self._last_press_at < cooldown:
            return False
        # Foreground-only input: skip when the game is not the active window.
        if not self._is_foreground():
            return False

        left = float(self.config.get("Left", 0.2))
        top = float(self.config.get("Top", 0.25))
        right = float(self.config.get("Right", 0.8))
        bottom = float(self.config.get("Bottom", 0.8))
        threshold = float(self.config.get("OCR Threshold", 0.5))
        matches = self.config.get("Prompt Text", ["闪避", "Dodge"])

        boxes = self.ocr(left, top, right, bottom, match=matches, threshold=threshold)
        if not boxes:
            return False

        box = boxes[0]
        key = str(self.config.get("Dodge Key", "shift")).strip()
        hold = float(self.config.get("Key Hold (s)", 0.05))
        logger.info(f"Dodge prompt detected: {box.name} conf={box.confidence:.2f} at {box}")
        self.info_set("Last Prompt", box.name)
        self._last_press_at = time.monotonic()
        # The prompt shows a Shift key icon above "闪避"; pressing Shift triggers the dodge.
        self.send_key(key, down_time=hold, after_sleep=0.05)
        self.log_info(f"Dodge prompt detected ({box.name}); pressed {key} to dodge.", notify=True)
        return True
