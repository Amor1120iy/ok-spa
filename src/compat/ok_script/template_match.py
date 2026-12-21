"""Raw single-scale template correlation through ok-script's public ``FeatureSet.find_feature``.

Why this adapter exists (ok-script 3.0.31)
------------------------------------------
``ok.feature.FeatureSet.FeatureSet.find_feature`` is the only public
template-matching entry in ok-script 3.0.31.  With an inline ``template=`` and
``category_name=None`` it runs ``cv2.matchTemplate`` over the whole frame and
returns ``Box`` objects, so the ordinary single-scale correlation can be
delegated to the framework instead of calling ``cv2.matchTemplate`` in project
code:

* :func:`raw_best_match` asks for ``limit=1`` and a threshold below the
  possible ``TM_CCOEFF_NORMED`` range, which returns the best score and its
  location (``FeatureSet`` uses its native best-match path for this);
* :func:`raw_find_matches` passes the caller's threshold and ``limit=0`` so
  ``FeatureSet`` returns all non-overlapping peaks above it, sorted by score.

What the public API cannot do
-----------------------------
The robust fallback in ``src/template_vision.py`` needs the *complete* score
map of every scale to combine ``min(raw_response, dog_response)`` pixel by
pixel before thresholding.  ``find_feature`` only returns boxes that already
passed a threshold; its ``target_height`` option shrinks the search area once
by ``INTER_AREA`` when the frame is at least 1.5x taller (no 0.9-1.1 pyramid,
no upscaling, no per-scale scoring); and its ``use_gray_scale`` / ``canny`` /
``frame_processor`` options do not expose a high-pass response map (a
``frame_processor`` only transforms the search area, not the template).
Those passes therefore stay in ``src/template_vision.py`` and are covered by
the comparison record in ``reports/template-match-comparison.md``.

Callers
-------
Only ``src/template_vision.py`` imports this module: it uses
:func:`raw_best_match` for the raw pass of ``best_template_match`` and
:func:`raw_find_matches` for the raw pass of ``find_template_matches``, which
in turn serves ``src/coffee/vision.py``, ``src/story_vision.py`` and
``src/tasks/robust_feature.py``.

Version guard
-------------
ok-script is pinned to 3.0.31.  :func:`template_match_contract_issues` checks
the installed version, the ``FeatureSet.__init__`` / ``FeatureSet.find_feature``
signatures and the instance attributes this adapter relies on.
``RawTemplateMatcher`` validates the contract before it constructs a
``FeatureSet``; a mismatch raises :class:`TemplateMatchContractError`, which
``src/template_vision.py`` logs once and answers with its own cv2 raw pass, so
the unverified public API is never called.

Removal conditions: delete this module and its two calls in
``src/template_vision.py`` once ok-script exposes a raw response-map API
(for example ``match_template(image, template) -> scores``) or public
scale/illumination options that cover the robust passes.
``TestTemplateMatchContract`` in ``tests/TestTemplateVision.py`` pins the
3.0.31 contract.
"""

from __future__ import annotations

import inspect
import threading

import cv2
import numpy as np

from src.compat.ok_script.executor_contract import (
    EXPECTED_OK_SCRIPT_VERSION,
    installed_ok_script_version,
)

# (parameter name, default) of FeatureSet.find_feature in ok-script 3.0.31.
FRAMEWORK_FIND_FEATURE_PARAMETERS = (
    ("self", inspect.Parameter.empty),
    ("mat", inspect.Parameter.empty),
    ("category_name", inspect.Parameter.empty),
    ("horizontal_variance", 0),
    ("vertical_variance", 0),
    ("threshold", 0),
    ("use_gray_scale", False),
    ("x", -1),
    ("y", -1),
    ("to_x", -1),
    ("to_y", -1),
    ("width", -1),
    ("height", -1),
    ("box", None),
    ("canny_lower", 0),
    ("canny_higher", 0),
    ("frame_processor", None),
    ("template", None),
    ("mask_function", None),
    ("match_method", cv2.TM_CCOEFF_NORMED),
    ("screenshot", False),
    ("limit", 0),
    ("target_height", 0),
)

# (parameter name, default) of FeatureSet.__init__ in ok-script 3.0.31.
FRAMEWORK_FEATURE_SET_INIT_PARAMETERS = (
    ("self", inspect.Parameter.empty),
    ("debug", inspect.Parameter.empty),
    ("coco_json", inspect.Parameter.empty),
    ("default_horizontal_variance", inspect.Parameter.empty),
    ("default_vertical_variance", inspect.Parameter.empty),
    ("default_threshold", 0.95),
    ("feature_processor", None),
    ("hcenter_features", None),
    ("vcenter_features", None),
    ("template_folder", None),
)

# Instance attributes this adapter sets/reads on its private FeatureSet.
_FEATURE_SET_ATTRIBUTES = ("width", "height", "feature_dict", "lock")

# TM_CCOEFF_NORMED scores live in [-1, 1]; a threshold below that range makes
# the framework return the global best match regardless of its score.
_BEST_MATCH_THRESHOLD = -1.000001

# Raw multi-peak lookups keep the cap the project's previous cv2 pass used.
RAW_PEAK_LIMIT = 32


class TemplateMatchContractError(RuntimeError):
    """The installed ok-script FeatureSet no longer matches the 3.0.31 contract."""


def _signature_issues(func, expected, label):
    issues = []
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError) as exc:
        return [f"{label} signature could not be inspected ({exc})"]
    parameters = signature.parameters
    for name, default in expected:
        parameter = parameters.get(name)
        if parameter is None:
            issues.append(f"{label} parameter {name!r} is missing")
            continue
        if parameter.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            issues.append(f"{label} parameter {name!r} is variadic")
            continue
        actual = parameter.default
        if default is inspect.Parameter.empty:
            if actual is not inspect.Parameter.empty:
                issues.append(
                    f"{label} parameter {name!r} should be required, found default {actual!r}"
                )
        elif actual is inspect.Parameter.empty:
            issues.append(f"{label} parameter {name!r} is now required")
        elif actual != default:
            issues.append(
                f"{label} parameter {name!r} default changed: expected {default!r}, found {actual!r}"
            )
    expected_names = {name for name, _ in expected}
    for name, parameter in parameters.items():
        if name in expected_names:
            continue
        if parameter.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        if parameter.default is inspect.Parameter.empty:
            issues.append(f"{label} has new required parameter {name!r}")
    return issues


def template_match_contract_issues(feature_set_cls=None, version=None):
    """Return every mismatch between the installed FeatureSet and this adapter.

    ``feature_set_cls`` defaults to ``ok.feature.FeatureSet.FeatureSet`` and
    ``version`` to the installed ok-script distribution version; tests may
    pass stand-ins.  An empty list means :class:`RawTemplateMatcher` may use
    the public API.
    """

    issues = []
    actual_version = installed_ok_script_version() if version is None else version
    if actual_version != EXPECTED_OK_SCRIPT_VERSION:
        issues.append(
            f"installed ok-script {actual_version or 'unknown'} does not match supported "
            f"{EXPECTED_OK_SCRIPT_VERSION}"
        )
    if feature_set_cls is None:
        try:
            from ok.feature.FeatureSet import FeatureSet as feature_set_cls
        except Exception as exc:  # pragma: no cover - only without ok-script installed
            issues.append(f"ok.feature.FeatureSet could not be imported ({exc})")
            return issues
    for name in ("check_size", "_check_dimensions", "find_feature", "find_one_feature"):
        if not callable(getattr(feature_set_cls, name, None)):
            issues.append(f"FeatureSet.{name}() is missing")
    issues.extend(
        _signature_issues(
            getattr(feature_set_cls, "__init__", None),
            FRAMEWORK_FEATURE_SET_INIT_PARAMETERS,
            "FeatureSet.__init__",
        )
    )
    find_feature = getattr(feature_set_cls, "find_feature", None)
    if find_feature is not None:
        issues.extend(
            _signature_issues(find_feature, FRAMEWORK_FIND_FEATURE_PARAMETERS, "FeatureSet.find_feature")
        )
    return issues


def _as_bgr(array: np.ndarray) -> np.ndarray:
    """Return a contiguous 3-channel view of ``array`` accepted by FeatureSet."""

    value = np.asarray(array)
    if value.ndim == 2:
        return cv2.cvtColor(value, cv2.COLOR_GRAY2BGR)
    if value.ndim == 3:
        if value.shape[2] == 1:
            return cv2.cvtColor(value[:, :, 0], cv2.COLOR_GRAY2BGR)
        if value.shape[2] == 4:
            return cv2.cvtColor(value, cv2.COLOR_BGRA2BGR)
        if value.shape[2] >= 3:
            return np.ascontiguousarray(value[:, :, :3])
    raise ValueError(f"unsupported template/image shape: {value.shape}")


class RawTemplateMatcher:
    """Thread-safe raw single-scale matcher backed by one ``FeatureSet``.

    One instance is reused for every lookup.  ``width``/``height`` are set to
    the incoming search area before each call so ``FeatureSet.check_size``
    sees an unchanged size and does not reset its feature cache or log a
    size-change line for every differently sized ROI.
    """

    def __init__(self, feature_set_cls=None, version=None):
        issues = template_match_contract_issues(feature_set_cls, version)
        if issues:
            raise TemplateMatchContractError("; ".join(issues))
        if feature_set_cls is None:
            from ok.feature.FeatureSet import FeatureSet as feature_set_cls
        self._feature_set = feature_set_cls(
            debug=False,
            coco_json="",
            default_horizontal_variance=0.0,
            default_vertical_variance=0.0,
            # ``find_feature`` replaces ``threshold=0`` with this default, so
            # 0.0 keeps "every peak at or above zero" semantics for callers.
            default_threshold=0.0,
            template_folder="",
        )
        for name in _FEATURE_SET_ATTRIBUTES:
            if not hasattr(self._feature_set, name):
                raise TemplateMatchContractError(f"FeatureSet instance has no {name!r} attribute")
        self._lock = threading.RLock()

    @staticmethod
    def _prepare(image, template):
        if not isinstance(image, np.ndarray) or not isinstance(template, np.ndarray):
            return None
        if image.size == 0 or template.size == 0 or image.ndim not in (2, 3) or template.ndim not in (2, 3):
            return None
        search = _as_bgr(image)
        tpl = _as_bgr(template)
        if tpl.dtype != search.dtype:
            tpl = tpl.astype(search.dtype)
        if tpl.shape[0] > search.shape[0] or tpl.shape[1] > search.shape[1]:
            return None
        return search, tpl

    def _find(self, search, tpl, threshold, limit):
        with self._lock:
            feature_set = self._feature_set
            feature_set.width = int(search.shape[1])
            feature_set.height = int(search.shape[0])
            return feature_set.find_feature(
                search,
                None,
                template=tpl,
                threshold=float(threshold),
                limit=int(limit),
            )

    def best_match(self, image, template):
        """Return ``(score, x, y)`` of the raw best correlation, or ``None``."""

        prepared = self._prepare(image, template)
        if prepared is None:
            return None
        boxes = self._find(prepared[0], prepared[1], _BEST_MATCH_THRESHOLD, 1)
        if not boxes:
            return None
        box = boxes[0]
        return float(box.confidence), int(box.x), int(box.y)

    def find_matches(self, image, template, *, threshold=0.8, limit=RAW_PEAK_LIMIT):
        """Return ``[(score, x, y), ...]`` non-overlapping raw peaks above ``threshold``."""

        prepared = self._prepare(image, template)
        if prepared is None:
            return []
        boxes = self._find(prepared[0], prepared[1], threshold, 0)
        matches = []
        for box in boxes:
            matches.append((float(box.confidence), int(box.x), int(box.y)))
            if limit and len(matches) >= limit:
                break
        return matches


_MATCHER_LOCK = threading.Lock()
_MATCHER = None


def _matcher():
    global _MATCHER
    with _MATCHER_LOCK:
        if _MATCHER is None:
            _MATCHER = RawTemplateMatcher()
        return _MATCHER


def raw_best_match(image, template):
    """Return ``(score, x, y)`` of the best raw correlation via FeatureSet."""

    return _matcher().best_match(image, template)


def raw_find_matches(image, template, *, threshold=0.8, limit=RAW_PEAK_LIMIT):
    """Return non-overlapping raw peaks above ``threshold`` via FeatureSet."""

    return _matcher().find_matches(image, template, threshold=threshold, limit=limit)
