from ok import Logger

from src.tasks.MyBaseTask import MyBaseTask
from src.tasks.diagnostics import read_text

logger = Logger.get_logger(__name__)


class ScreenReadTask(MyBaseTask):
    """Capture the current frame, recognize text in a region, and log the text with positions."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "Screen Text Scan"
        self.description = "Capture the current frame, recognize text in a region, and log the text with positions."
        self.default_config.update({
            "Left": 0.0,
            "Top": 0.0,
            "Right": 1.0,
            "Bottom": 1.0,
            "Save Screenshot": True,
        })
        self.config_description.update({
            "Left": "Relative X (0-1) of the OCR region's top-left corner.",
            "Top": "Relative Y (0-1) of the OCR region's top-left corner.",
            "Right": "Relative X (0-1) of the OCR region's bottom-right corner.",
            "Bottom": "Relative Y (0-1) of the OCR region's bottom-right corner.",
            "Save Screenshot": "Save the frame with OCR boxes to the screenshots folder.",
        })

    def validate_config(self, key, value):
        if key not in ("Left", "Top", "Right", "Bottom"):
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return f"{key} must be a number between 0 and 1."
        if not 0 <= value <= 1:
            return f"{key} must be between 0 and 1."
        # Config 初始化已有用户配置时会先调用校验，此时 self.config 可能还没赋值
        current = self.config if getattr(self, "config", None) is not None else self.default_config
        if key in ("Left", "Right"):
            left = value if key == "Left" else current.get("Left", 0.0)
            right = value if key == "Right" else current.get("Right", 1.0)
            if left >= right:
                return "Left must be smaller than Right."
        if key in ("Top", "Bottom"):
            top = value if key == "Top" else current.get("Top", 0.0)
            bottom = value if key == "Bottom" else current.get("Bottom", 1.0)
            if top >= bottom:
                return "Top must be smaller than Bottom."
        return None

    def run(self):
        left = float(self.config.get("Left", 0.0))
        top = float(self.config.get("Top", 0.0))
        right = float(self.config.get("Right", 1.0))
        bottom = float(self.config.get("Bottom", 1.0))
        boxes = read_text(self, left, top, right, bottom, threshold=0.2, log=True, expect_text=True)  # 空结果保留诊断。
        lines = []
        for box in boxes:
            line = (f"{box.name}  @({box.x},{box.y},{box.width},{box.height}) "
                    f"conf={box.confidence:.2f}")
            lines.append(line)
            logger.info(f"OCR: {line}")
        texts = [box.name for box in boxes]
        self.info_set("Recognized Count", len(boxes))
        self.info_set("Recognized Text", texts)
        self.info_set("Recognized Lines", lines)
        if boxes:
            self.log_info(f"Recognized {len(boxes)} text items: {texts}", notify=True)
        else:
            self.log_info("No text recognized in the selected region.", notify=True)
        if boxes and self.config.get("Save Screenshot", True):  # 空结果已按限频策略处理。
            self.screenshot('screenread', show_box=True)
