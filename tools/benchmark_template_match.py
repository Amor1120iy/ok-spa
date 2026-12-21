"""Offline comparison of ok-script's public matcher, local cv2 and the robust fallback.

Run with the project venv (no game or GUI needed):

    .\\.venv\\Scripts\\python.exe tools\\benchmark_template_match.py

Every sample is a repository screenshot/template or a deterministic synthetic
transform of one (scale resize, gamma, brightness, veil, shadow, glow, blur).
The tables printed here are the source data for
``reports/template-match-comparison.md``.  Timing numbers are informational
for this machine and are not an acceptance threshold.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.coffee import vision  # noqa: E402
from src.compat.ok_script import template_match  # noqa: E402
from src.story_vision import (  # noqa: E402
    _ANCHOR_SPECS,
    _ANCHOR_THRESHOLDS,
    normalize_story_frame,
)
from src.template_vision import (  # noqa: E402
    ROBUST_SCALES,
    best_template_match,
    find_template_matches,
)


def _read(path: Path) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)


def _cv2_raw(image: np.ndarray, template: np.ndarray) -> tuple[float, tuple[int, int]]:
    response = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
    np.nan_to_num(response, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
    _, score, _, location = cv2.minMaxLoc(response)
    return float(score), (int(location[0]), int(location[1]))


def _fmt_loc(location) -> str:
    return f"({location[0]},{location[1]})"


def _row(**values) -> dict:
    return values


def collect_raw_rows() -> list[dict]:
    rows = []
    clue_frame = _read(ROOT / "tests" / "images" / "clue_collection_16x9.png")
    clue_template = _read(ROOT / "assets" / "templates" / "线索1_1920x1080_1056_285.png")
    rows.append(_sample("clue_real", "raw", clue_frame, clue_template, 0.8))

    story_frame = normalize_story_frame(_read(ROOT / "tests" / "images" / "skip_story_screen_16x9.png"))
    gray = cv2.cvtColor(story_frame, cv2.COLOR_BGR2GRAY)
    for key in ("arrows", "pause", "tip"):
        filename, (left, top, right, bottom) = _ANCHOR_SPECS[key]
        template = cv2.imread(str(ROOT / "assets" / "story" / filename), cv2.IMREAD_GRAYSCALE)
        rows.append(
            _sample(
                f"story_{key}_real",
                "raw",
                gray[top:bottom, left:right],
                template,
                _ANCHOR_THRESHOLDS[key],
                note="skip_story_screen_16x9.png normalized to 2560x1440",
            )
        )
    hud_frame = normalize_story_frame(_read(ROOT / "tests" / "images" / "exploration_hud_16x9.png"))
    hud_gray = cv2.cvtColor(hud_frame, cv2.COLOR_BGR2GRAY)
    for key in ("hud", "esc"):
        filename, (left, top, right, bottom) = _ANCHOR_SPECS[key]
        template = cv2.imread(str(ROOT / "assets" / "story" / filename), cv2.IMREAD_GRAYSCALE)
        rows.append(
            _sample(
                f"story_{key}_real",
                "raw",
                hud_gray[top:bottom, left:right],
                template,
                _ANCHOR_THRESHOLDS[key],
                note="exploration_hud_16x9.png normalized to 2560x1440",
            )
        )

    rng = np.random.default_rng(7)
    noise = rng.integers(0, 256, (220, 260, 3), dtype=np.uint8)
    rows.append(_sample("coffee_mark_noise_negative", "raw", noise, vision.UI["mark"], 0.9))
    return rows


def _sample(name, kind, image, template, threshold, note=""):
    cv2_score, cv2_location = _cv2_raw(image, template)
    public_score, public_x, public_y = template_match.raw_best_match(image, template)
    public_location = (public_x, public_y)
    best = best_template_match(image, template, threshold=threshold)
    return _row(
        name=name,
        kind=kind,
        image_shape=list(image.shape),
        template_shape=list(template.shape),
        threshold=threshold,
        cv2_raw=round(cv2_score, 6),
        cv2_location=list(cv2_location),
        public_raw=round(public_score, 6),
        public_location=list(public_location),
        agree=abs(cv2_score - public_score) < 1e-6 and cv2_location == public_location,
        best_score=round(best.score, 6),
        best_mode=best.mode,
        best_scale=round(best.scale, 4),
        best_box=[best.x, best.y, best.width, best.height],
        note=note,
    )


def _canvas_with(patch: np.ndarray, height: int, width: int, left: int, top: int) -> np.ndarray:
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    canvas[top : top + patch.shape[0], left : left + patch.shape[1]] = patch
    return canvas


def collect_scale_rows() -> list[dict]:
    rows = []
    clue_template = _read(ROOT / "assets" / "templates" / "线索1_1920x1080_1056_285.png")
    for scale in ROBUST_SCALES:
        if scale == 1.0:
            continue
        interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        patch = cv2.resize(clue_template, None, fx=scale, fy=scale, interpolation=interpolation)
        frame = _canvas_with(patch, 800, 1600, 300, 180)
        rows.append(_scale_row(f"clue_scale_{scale:.2f}", frame, clue_template, 0.8))

    mark = vision.UI["mark"]
    scaled = cv2.resize(mark, None, fx=0.9, fy=0.9, interpolation=cv2.INTER_AREA)
    black = _canvas_with(scaled, 220, 260, 30, 80)
    rows.append(_scale_row("coffee_mark_scale_0.90_black", black, mark, 0.9))
    rng = np.random.default_rng(5)
    background = rng.integers(40, 200, (220, 260, 3), dtype=np.uint8)
    background[80 : 80 + scaled.shape[0], 30 : 30 + scaled.shape[1]] = scaled
    rows.append(_scale_row("coffee_mark_scale_0.90_noise_bg", background, mark, 0.9))

    doubled = np.zeros((260, 360, 3), dtype=np.uint8)
    for left, top in ((20, 80), (150, 190)):
        doubled[top : top + scaled.shape[0], left : left + scaled.shape[1]] = scaled
    matches = find_template_matches(doubled, mark, threshold=0.9)
    rows.append(
        _row(
            name="coffee_mark_two_scaled_copies",
            raw_score=round(template_match.raw_best_match(doubled, mark)[0], 6),
            robust_score=None,
            mode=f"robust x{len(matches)}",
            scale=0.9,
            box=[[m.x, m.y, m.width, m.height] for m in matches],
        )
    )
    return rows


def _scale_row(name, frame, template, threshold):
    raw_score, _ = _cv2_raw(frame, template)
    public_score, _, _ = template_match.raw_best_match(frame, template)
    best = best_template_match(frame, template, threshold=threshold)
    return _row(
        name=name,
        raw_score=round(raw_score, 6),
        public_raw=round(public_score, 6),
        robust_score=round(best.score, 6),
        mode=best.mode,
        scale=round(best.scale, 4),
        box=[best.x, best.y, best.width, best.height],
    )


def collect_illumination_rows() -> list[dict]:
    rows = []
    clue_frame = _read(ROOT / "tests" / "images" / "clue_collection_16x9.png")
    clue_template = _read(ROOT / "assets" / "templates" / "线索1_1920x1080_1056_285.png")
    height, width = clue_frame.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    gradient = (xx / (width - 1) * 0.7 + yy / (height - 1) * 0.3)[:, :, None]
    clue_variants = {
        "clue_gamma_1.8": np.clip(255 * (clue_frame / 255.0) ** 1.8, 0, 255).astype(np.uint8),
        "clue_gamma_3.0": np.clip(255 * (clue_frame / 255.0) ** 3.0, 0, 255).astype(np.uint8),
        "clue_brightness_+40": cv2.convertScaleAbs(clue_frame, alpha=1.0, beta=40),
        "clue_brightness_-40": cv2.convertScaleAbs(clue_frame, alpha=1.0, beta=-40),
        "clue_gradient_glow": np.clip(clue_frame.astype(np.float32) + gradient * 180, 0, 255).astype(np.uint8),
        "clue_gradient_dark": np.clip(clue_frame.astype(np.float32) * (1 - gradient * 0.6), 0, 255).astype(np.uint8),
        "clue_washed": np.clip(clue_frame.astype(np.float32) * 0.45 + gradient * 255 * 0.55, 0, 255).astype(np.uint8),
    }
    for name, variant in clue_variants.items():
        rows.append(_illum_row(name, variant, clue_template, 0.8))

    mark = vision.UI["mark"]
    x, y = (int(value) for value in vision.UI["markxy"])
    mh, mw = mark.shape[:2]
    home = _canvas_with(mark, 1080, 1920, x, y)
    roi_box = (slice(y - 5, y + mh + 5), slice(x - 10, x + mw + 10))
    m = mark.astype(np.float32).copy()
    shadow = np.linspace(0.25, 1.0, mw, dtype=np.float32)[None, :, None]
    my, mx = np.mgrid[0:mh, 0:mw].astype(np.float32)
    halo = np.exp(-(((mx - mw * 0.75) / (mw * 0.25)) ** 2 + ((my - mh * 0.5) / (mh * 0.6)) ** 2))[:, :, None] * 170.0
    mark_variants = {
        "mark_gamma_1.8": np.clip(255 * (home / 255.0) ** 1.8, 0, 255).astype(np.uint8),
        "mark_gamma_0.55": np.clip(255 * (home / 255.0) ** 0.55, 0, 255).astype(np.uint8),
        "mark_contrast_0.55": cv2.convertScaleAbs(home, alpha=0.55),
        "mark_brightness_+60": cv2.convertScaleAbs(home, alpha=1.0, beta=60),
        "mark_shadow_ramp": _canvas_with(np.clip(m * shadow, 0, 255).astype(np.uint8), 1080, 1920, x, y),
        "mark_glow_halo": _canvas_with(np.clip(m + halo, 0, 255).astype(np.uint8), 1080, 1920, x, y),
        "mark_blur_sigma1.2": _canvas_with(cv2.GaussianBlur(mark, (0, 0), 1.2), 1080, 1920, x, y),
    }
    for name, variant in mark_variants.items():
        rows.append(_illum_row(name, variant[roi_box], mark, 0.9))
    return rows


def _illum_row(name, image, template, threshold):
    raw_score, _ = _cv2_raw(image, template)
    best = best_template_match(image, template, threshold=threshold)
    return _row(
        name=name,
        raw_score=round(raw_score, 6),
        best_score=round(best.score, 6),
        mode=best.mode,
        scale=round(best.scale, 4),
        delta=round(best.score - raw_score, 6),
    )


def collect_public_alternative_rows() -> list[dict]:
    """What the other public FeatureSet options give on the scaled-mark frame."""

    from ok.feature.FeatureSet import FeatureSet

    mark = vision.UI["mark"]
    scaled = cv2.resize(mark, None, fx=0.9, fy=0.9, interpolation=cv2.INTER_AREA)
    frame = _canvas_with(scaled, 1080, 1920, 1328, 436)
    rows = []

    def probe(name, limit=3, **kwargs):
        feature_set = FeatureSet(
            debug=False,
            coco_json="",
            default_horizontal_variance=0.0,
            default_vertical_variance=0.0,
            default_threshold=0.8,
            template_folder="",
        )
        feature_set.width, feature_set.height = frame.shape[1], frame.shape[0]
        started = time.perf_counter()
        boxes = feature_set.find_feature(frame, None, template=mark, limit=limit, **kwargs)
        elapsed = (time.perf_counter() - started) * 1000
        rows.append(
            _row(
                option=name,
                threshold=kwargs.get("threshold"),
                target_height=kwargs.get("target_height"),
                use_gray_scale=kwargs.get("use_gray_scale", False),
                boxes=[
                    [round(float(b.confidence), 6), int(b.x), int(b.y), int(b.width), int(b.height)]
                    for b in boxes
                ],
                ms=round(elapsed, 2),
            )
        )

    probe("threshold=0.9 (default)", threshold=0.9)
    probe("threshold=0.9 target_height=100", threshold=0.9, target_height=100)
    probe("threshold=0.8 target_height=100", threshold=0.8, target_height=100)
    probe("threshold=0.9 use_gray_scale=True", threshold=0.9, use_gray_scale=True)
    probe("best raw limit=1 (threshold=-1.000001)", threshold=-1.000001, limit=1)
    return rows


def collect_timing() -> dict:
    clue_frame = _read(ROOT / "tests" / "images" / "clue_collection_16x9.png")
    clue_template = _read(ROOT / "assets" / "templates" / "线索1_1920x1080_1056_285.png")
    template_match.raw_best_match(clue_frame, clue_template)  # warm the singleton
    repeats = 10
    started = time.perf_counter()
    for _ in range(repeats):
        template_match.raw_best_match(clue_frame, clue_template)
    public_ms = (time.perf_counter() - started) * 1000 / repeats
    started = time.perf_counter()
    for _ in range(repeats):
        _cv2_raw(clue_frame, clue_template)
    cv2_ms = (time.perf_counter() - started) * 1000 / repeats
    return {"clue_raw_public_ms": round(public_ms, 2), "clue_raw_cv2_ms": round(cv2_ms, 2), "repeats": repeats}


def render(data: dict) -> str:
    lines = ["# Template matching comparison data", ""]
    lines += ["## A. Raw single-scale path (public FeatureSet vs local cv2 reference)", ""]
    lines += ["| sample | frame | template | threshold | cv2 raw | public raw | agree | best (mode/score/scale/box) |", "|---|---|---|---|---|---|---|---|"]
    for r in data["raw"]:
        lines.append(
            f"| {r['name']} | {r['image_shape']} | {r['template_shape']} | {r['threshold']} | "
            f"{r['cv2_raw']:.6f}@{_fmt_loc(r['cv2_location'])} | {r['public_raw']:.6f}@{_fmt_loc(r['public_location'])} | "
            f"{r['agree']} | {r['best_mode']}/{r['best_score']:.6f}/{r['best_scale']}/{r['best_box']} |"
        )
    lines += ["", "## B. Scale fallback (raw below threshold -> robust pyramid + DoG min-combination)", ""]
    lines += ["| scenario | raw (cv2) | public raw | robust best | mode | scale | box / boxes |", "|---|---|---|---|---|---|---|"]
    for r in data["scale"]:
        lines.append(
            f"| {r['name']} | {r['raw_score']:.6f} | {r.get('public_raw', '')} | {r['robust_score']} | {r['mode']} | {r['scale']} | {r['box']} |"
        )
    lines += ["", "## C. Illumination / blur probes", ""]
    lines += ["| scenario | raw (cv2) | best | mode | scale | delta |", "|---|---|---|---|---|---|"]
    for r in data["illumination"]:
        lines.append(
            f"| {r['name']} | {r['raw_score']:.6f} | {r['best_score']:.6f} | {r['mode']} | {r['scale']} | {r['delta']:+.6f} |"
        )
    lines += ["", "## D. Public FeatureSet options on the scaled-mark frame (1080x1920, mark at 0.9)", ""]
    lines += ["| option | boxes [confidence, x, y, w, h] | ms |", "|---|---|---|"]
    for r in data["public_options"]:
        lines.append(f"| {r['option']} | {r['boxes']} | {r['ms']} |")
    lines += ["", "## E. Timing (informational, this machine)", ""]
    lines.append(f"- clue raw public FeatureSet: {data['timing']['clue_raw_public_ms']} ms/call ({data['timing']['repeats']} calls)")
    lines.append(f"- clue raw local cv2: {data['timing']['clue_raw_cv2_ms']} ms/call ({data['timing']['repeats']} calls)")
    return "\n".join(lines)


def main() -> int:
    data = {
        "raw": collect_raw_rows(),
        "scale": collect_scale_rows(),
        "illumination": collect_illumination_rows(),
        "public_options": collect_public_alternative_rows(),
        "timing": collect_timing(),
    }
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(render(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
