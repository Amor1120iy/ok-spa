"""Add project-side template groups to ok-script's installed Templates tab.

``ok-script`` owns the markup UI and its COCO file.  This module subclasses the
tab only after configuration is ready and before ``ok.start()`` builds windows;
the original annotations and widget layout remain intact.
"""

from __future__ import annotations

import importlib
import os
from typing import Callable

from PySide6.QtWidgets import QHBoxLayout, QLineEdit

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
            self.error_label.setText(str(error))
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

        alert_error(self.tr("Group update failed: {}").format(error))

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
    module = importlib.import_module("ok.ui.qt.tasks.TemplateTab")
    module.TemplateTab = GroupedTemplateTab
    return GroupedTemplateTab
