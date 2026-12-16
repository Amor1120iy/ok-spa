"""Add project-side template groups to ok-script's installed Templates tab.

``ok-script`` owns the markup UI and its COCO file.  This module subclasses the
tab only after configuration is ready and before ``ok.start()`` builds windows;
the original annotations and widget layout remain intact.
"""

from __future__ import annotations

import importlib
import os
from typing import Callable

from PySide6.QtCore import QCoreApplication, QLocale, QTranslator
from PySide6.QtWidgets import QHBoxLayout, QLineEdit

from ok.ui.qt.common.config import cfg
from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.dialogs import Dialog, confirm
from ok.ui.qt.kit.feedback import show_toast
from ok.ui.qt.kit.inputs import ComboBox
from ok.ui.qt.kit.labels import Label
from ok.ui.qt.tasks.TemplateTab import TemplateTab

from src.template_groups import (
    TemplateGroupBook,
    TemplateGroupError,
    groups_path_for_coco,
    validate_group_name,
)

# ok-script's bundled Qt translations only cover its own sources, so the strings
# added by this module need their own catalog.  Simplified Chinese is the
# project's primary UI language; every other language falls back to the source
# English text.
_ZH_CN = {
    "Template group name": "分组名称",
    "For example: 16:9 combat": "例如：16:9 战斗",
    "Move to group": "移动到分组",
    "Choose where the selected template should appear.": "选择所选模板要显示在哪个分组中。",
    "Move": "移动",
    "Ungrouped": "未分组",
    "Group": "分组",
    "Filter templates by group": "按分组筛选模板",
    "New Group": "新建分组",
    "Rename": "重命名",
    "Delete Group": "删除分组",
    "Assign Selected": "移动所选",
    "Move the selected template to a group": "将所选模板移动到分组",
    "All groups": "全部分组",
    "No templates in this group": "该分组暂无模板",
    "No templates yet": "暂无模板",
    "Create": "创建",
    "A group named '{}' already exists.": "名为“{}”的分组已存在。",
    "Group created: {}": "已创建分组：{}",
    "Rename Group": "重命名分组",
    "Delete": "删除",
    "Delete the group '{}'? Its templates stay in the library as ungrouped.": "删除分组“{}”？其中的模板会保留在模板库中，并变为未分组。",
    "Moved to {}": "已移动到“{}”",
    "Group update failed: {}": "分组更新失败：{}",
    # English templates for TemplateGroupError.code, translated before formatting.
    "Group name must be text.": "分组名称必须是文本。",
    "Group name cannot be empty.": "分组名称不能为空。",
    "Group name cannot exceed {} characters.": "分组名称不能超过 {} 个字符。",
    "Group name cannot contain control characters.": "分组名称不能包含控制字符。",
    "Unknown group: {}": "未知分组：{}",
    "Group already exists: {}": "分组已存在：{}",
    "Image name cannot be empty.": "图片名称不能为空。",
}

_GROUP_ERROR_TEMPLATES = {
    "name_not_text": "Group name must be text.",
    "empty_name": "Group name cannot be empty.",
    "name_too_long": "Group name cannot exceed {} characters.",
    "control_chars": "Group name cannot contain control characters.",
    "unknown_group": "Unknown group: {}",
    "duplicate_group": "Group already exists: {}",
    "empty_image_name": "Image name cannot be empty.",
}

_GROUP_UI_CONTEXTS = frozenset({"GroupedTemplateTab", "_GroupNameDialog", "_MoveToGroupDialog"})


def _uses_simplified_chinese(locale: QLocale) -> bool:
    return locale.language() == QLocale.Language.Chinese and locale.script() in (
        QLocale.Script.SimplifiedHanScript,
        QLocale.Script.AnyScript,
    )


class _GroupUiTranslator(QTranslator):
    """Translate this module's Qt strings when the UI is Simplified Chinese."""

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        if context not in _GROUP_UI_CONTEXTS or not _uses_simplified_chinese(cfg.language.value):
            return None
        return _ZH_CN.get(sourceText)

    def isEmpty(self) -> bool:
        return False


_ui_translator: _GroupUiTranslator | None = None


def _ensure_ui_translator() -> _GroupUiTranslator | None:
    """Install the project translator once, as soon as a QApplication exists."""
    global _ui_translator
    if _ui_translator is not None:
        return _ui_translator
    app = QCoreApplication.instance()
    if app is None:
        return None
    translator = _GroupUiTranslator(app)
    app.installTranslator(translator)
    _ui_translator = translator
    return translator


def _group_error_text(translate, error: Exception) -> str:
    if isinstance(error, TemplateGroupError):
        template = _GROUP_ERROR_TEMPLATES.get(error.code)
        if template is not None:
            try:
                return translate(template).format(*error.params)
            except (IndexError, KeyError, ValueError):
                pass
    return str(error)


class _GroupNameDialog(Dialog):
    def __init__(
        self,
        parent,
        title: str,
        ok_text: str,
        initial: str = "",
        reject_reason: Callable[[str], str | None] | None = None,
    ):
        super().__init__(parent, title, message=self.tr("Template group name"), ok_text=ok_text)
        self.group_name = ""
        self._reject_reason = reject_reason
        self.edit = QLineEdit(self.panel)
        self.edit.setMaxLength(40)
        self.edit.setPlaceholderText(self.tr("For example: 16:9 combat"))
        self.edit.setText(initial)
        self.edit.returnPressed.connect(self.accept)
        self.body.addWidget(self.edit)
        self.error_label = Label("", "secondary", self.panel, word_wrap=True)
        self.error_label.setVisible(False)
        self.body.addWidget(self.error_label)

    def validate(self) -> bool:
        try:
            name = validate_group_name(self.edit.text())
        except TemplateGroupError as error:
            self.error_label.setText(_group_error_text(self.tr, error))
            self.error_label.setVisible(True)
            return False
        reason = self._reject_reason(name) if self._reject_reason else None
        if reason:
            self.error_label.setText(reason)
            self.error_label.setVisible(True)
            return False
        self.group_name = name
        return True


class _MoveToGroupDialog(Dialog):
    def __init__(self, parent, groups: list[str], current: str | None):
        super().__init__(
            parent,
            self.tr("Move to group"),
            message=self.tr("Choose where the selected template should appear."),
            ok_text=self.tr("Move"),
        )
        self.combo = ComboBox(parent=self.panel)
        self.combo.addItem(self.tr("Ungrouped"), None)
        for group in groups:
            self.combo.addItem(group, group)
        index = self.combo.findData(current)
        self.combo.setCurrentIndex(index if index >= 0 else 0)
        self.body.addWidget(self.combo)

    @property
    def selected_group(self) -> str | None:
        return self.combo.currentData()


class GroupedTemplateTab(TemplateTab):
    """TemplateTab with a sidecar group index, group filters and assignments."""

    def __init__(self, *args, **kwargs):
        _ensure_ui_translator()
        self._group_book = TemplateGroupBook(groups_path_for_coco(self._coco_path()))
        self._group_filter: str | None = None
        self._group_bar_ready = False
        super().__init__(*args, **kwargs)

    @staticmethod
    def _coco_path() -> str:
        from ok.ui.qt.tasks.TemplateTab import get_coco_path

        return get_coco_path()

    # -- toolbar ---------------------------------------------------------
    def init_ui(self):
        super().init_ui()
        self._group_bar = QHBoxLayout()
        self._group_bar.setSpacing(8)
        self._group_bar.addWidget(Label(self.tr("Group"), "secondary", self))

        self.group_combo = ComboBox(parent=self)
        self.group_combo.setMinimumWidth(190)
        self.group_combo.setToolTip(self.tr("Filter templates by group"))
        self.group_combo.currentIndexChanged.connect(self._on_group_changed)
        self._group_bar.addWidget(self.group_combo)

        self.new_group_btn = Button(self.tr("New Group"), variant="secondary", parent=self)
        self.new_group_btn.clicked.connect(self._create_group)
        self._group_bar.addWidget(self.new_group_btn)

        self.rename_group_btn = Button(self.tr("Rename"), variant="subtle", parent=self)
        self.rename_group_btn.clicked.connect(self._rename_group)
        self._group_bar.addWidget(self.rename_group_btn)

        self.delete_group_btn = Button(self.tr("Delete Group"), variant="subtle", parent=self)
        self.delete_group_btn.clicked.connect(self._delete_group)
        self._group_bar.addWidget(self.delete_group_btn)

        self.assign_group_btn = Button(self.tr("Assign Selected"), variant="secondary", parent=self)
        self.assign_group_btn.setToolTip(self.tr("Move the selected template to a group"))
        self.assign_group_btn.clicked.connect(self._assign_selected)
        self._group_bar.addWidget(self.assign_group_btn)
        self._group_bar.addStretch(1)

        # Place groups directly below the title/search/actions toolbar.
        self.layout().insertLayout(1, self._group_bar)
        self._group_bar_ready = True
        self._refresh_group_controls()
        self._update_selection_buttons()

    def _refresh_group_controls(self):
        if not self._group_bar_ready:
            return
        if self._group_filter not in self._group_book:
            self._group_filter = None
        self.group_combo.blockSignals(True)
        self.group_combo.clear()
        self.group_combo.addItem(self.tr("All groups"), None)
        for group in self._group_book.groups():
            self.group_combo.addItem(group, group)
        index = self.group_combo.findData(self._group_filter)
        self.group_combo.setCurrentIndex(index if index >= 0 else 0)
        self.group_combo.blockSignals(False)
        has_group = self._group_filter is not None
        self.rename_group_btn.setEnabled(has_group)
        self.delete_group_btn.setEnabled(has_group)
        self._update_group_action_buttons()

    def _update_group_action_buttons(self):
        if not self._group_bar_ready:
            return
        editable = not self._grid_loading and self.markup_window is None and not self._capturing
        self.new_group_btn.setEnabled(editable)
        self.rename_group_btn.setEnabled(editable and self._group_filter is not None)
        self.delete_group_btn.setEnabled(editable and self._group_filter is not None)
        self.assign_group_btn.setEnabled(editable and self.selected_image is not None)

    def _update_selection_buttons(self):
        super()._update_selection_buttons()
        self._update_group_action_buttons()

    # -- filtering -------------------------------------------------------
    def _image_matches_search(self, image_path, category_names):
        if not super()._image_matches_search(image_path, category_names):
            return False
        if self._group_filter is None:
            return True
        return self._group_book.group_of(image_path) == self._group_filter

    def apply_filter(self):
        super().apply_filter()
        if self._group_filter is not None and not self._visible_image_paths:
            self.empty_label.setText(self.tr("No templates in this group"))
        elif hasattr(self, "empty_label"):
            self.empty_label.setText(self.tr("No templates yet"))
        self._update_group_action_buttons()

    def _on_group_changed(self, _index):
        if not self._group_bar_ready:
            return
        self._group_filter = self.group_combo.currentData()
        self.rename_group_btn.setEnabled(self._group_filter is not None)
        self.delete_group_btn.setEnabled(self._group_filter is not None)
        self.apply_filter()

    # -- group actions ---------------------------------------------------
    def _create_group(self):
        dialog = _GroupNameDialog(
            self,
            self.tr("New Group"),
            self.tr("Create"),
            reject_reason=lambda name: (
                self.tr("A group named '{}' already exists.").format(self._group_book._find_name(name) or name)
                if name in self._group_book
                else None
            ),
        )
        if not dialog.exec():
            return
        try:
            name = self._group_book.create_group(dialog.group_name)
        except (TemplateGroupError, OSError) as error:
            self._alert_error(error)
            return
        # Immediately switch to the new group: the next Screenshot lands in it.
        self._group_filter = name
        self._refresh_group_controls()
        self.apply_filter()
        show_toast(self, self.tr("Group created: {}").format(name), tone="success")

    def _rename_group(self):
        old = self._group_filter
        if old is None:
            return
        dialog = _GroupNameDialog(
            self,
            self.tr("Rename Group"),
            self.tr("Rename"),
            initial=old,
            reject_reason=lambda name: (
                self.tr("A group named '{}' already exists.").format(self._group_book._find_name(name) or name)
                if self._group_book._find_name(name) not in (None, old)
                else None
            ),
        )
        if not dialog.exec() or dialog.group_name == old:
            return
        try:
            name = self._group_book.rename_group(old, dialog.group_name)
        except (TemplateGroupError, OSError) as error:
            self._alert_error(error)
            return
        self._group_filter = name
        self._refresh_group_controls()
        self.apply_filter()

    def _delete_group(self):
        name = self._group_filter
        if name is None:
            return
        if not confirm(
            self,
            self.tr("Delete Group"),
            self.tr("Delete the group '{}'? Its templates stay in the library as ungrouped.").format(name),
            ok_text=self.tr("Delete"),
            danger=True,
        ):
            return
        try:
            self._group_book.delete_group(name)
        except (TemplateGroupError, OSError) as error:
            self._alert_error(error)
            return
        self._group_filter = None
        self._refresh_group_controls()
        self.apply_filter()

    def _assign_selected(self):
        image = self.selected_image
        if not image:
            return
        current = self._group_book.group_of(image)
        dialog = _MoveToGroupDialog(self, self._group_book.groups(), current)
        if not dialog.exec():
            return
        target = dialog.selected_group
        if target == current:
            return
        try:
            self._group_book.assign(image, target)
        except (TemplateGroupError, OSError) as error:
            self._alert_error(error)
            return
        self.apply_filter()
        show_toast(
            self,
            self.tr("Moved to {}").format(target or self.tr("Ungrouped")),
            tone="success",
        )

    def _alert_error(self, error: Exception):
        from ok.ui.qt.util.Alert import alert_error

        alert_error(self.tr("Group update failed: {}").format(_group_error_text(self.tr, error)))

    # -- lifecycle hooks -------------------------------------------------
    def _on_load_finished(self, items, seq):
        super()._on_load_finished(items, seq)
        if seq != getattr(self, "_load_sequence", 0):
            return
        try:
            self._group_book.prune(item["path"] for item in self._image_items)
        except OSError:
            pass
        self._refresh_group_controls()
        self.apply_filter()

    def _add_image_to_coco(self, image_path):
        super()._add_image_to_coco(image_path)
        if self._group_filter is not None and self._group_filter in self._group_book:
            self._group_book.assign(image_path, self._group_filter)

    def delete_image(self):
        selected = self.selected_image
        super().delete_image()
        if selected and not os.path.exists(selected):
            try:
                self._group_book.remove_image(selected)
            except OSError:
                pass


def install_template_groups():
    """Install the grouped tab before ok-script lazily imports TemplateTab."""
    _ensure_ui_translator()
    module = importlib.import_module("ok.ui.qt.tasks.TemplateTab")
    module.TemplateTab = GroupedTemplateTab
    return GroupedTemplateTab
