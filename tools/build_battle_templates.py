"""Export annotated combat prompt icons from the project template folder."""

from __future__ import annotations

import json
from pathlib import Path

import cv2


ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "ok_templates"
OUTPUT_DIR = ROOT / "assets" / "battle"
ANNOTATIONS = SOURCE_DIR / "coco_annotations.json"

# The annotation names are the game's own prompt labels.  Keep the exported
# files language-independent: matching uses the picture, never OCR text.
TEMPLATE_EXPORTS = {
    "化解": "resolve_prompt_2304x1440.png",
    "闪避": "dodge_prompt_2304x1440.png",
}


def build_templates(source_dir: Path = SOURCE_DIR, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    annotations = json.loads((source_dir / "coco_annotations.json").read_text(encoding="utf-8"))
    images = {item["id"]: item for item in annotations["images"]}
    categories = {item["id"]: item["name"] for item in annotations["categories"]}
    wanted = {name: output for name, output in TEMPLATE_EXPORTS.items()}
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for annotation in annotations["annotations"]:
        name = categories.get(annotation["category_id"])
        if name not in wanted:
            continue
        image = images[annotation["image_id"]]
        frame = cv2.imread(str(source_dir / image["file_name"]), cv2.IMREAD_GRAYSCALE)
        if frame is None:
            raise FileNotFoundError(source_dir / image["file_name"])
        x, y, width, height = (int(round(value)) for value in annotation["bbox"])
        crop = frame[y:y + height, x:x + width]
        if crop.shape != (height, width):
            raise ValueError(f"invalid {name} annotation for {image['file_name']}: {annotation['bbox']}")
        output = output_dir / wanted.pop(name)
        if not cv2.imwrite(str(output), crop):
            raise OSError(f"failed to write {output}")
        written.append(output)
    if wanted:
        raise ValueError(f"missing annotations for: {', '.join(wanted)}")
    return written


if __name__ == "__main__":
    for path in build_templates():
        print(path)
