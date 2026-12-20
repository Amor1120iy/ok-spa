"""Row editor for the ordered training queue.

Each row picks a category, one of its dungeons and a run count directly.
The dialog only edits a local list of :class:`QueueItem` values; the task
settings panel commits the returned items to the task configuration.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, ComboBox, Label, NumberBox
from src import training_options, training_queue
from src.ui_text import tr as _tr


class QueueEntryRow(QWidget):
    """One queue entry: category, dungeon, 1–8 runs and order controls."""

    def __init__(self, item: training_queue.QueueItem, parent=None):
        super().__init__(parent)
        self.setObjectName("trainingQueueEntry")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.position_label = Label("", "secondary", self)
        self.position_label.setObjectName("trainingQueueEntryPosition")
        self.position_label.setFixedWidth(22)
        self.position_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.position_label)

        self.category_combo = ComboBox(parent=self)
        self.category_combo.setObjectName("trainingQueueEntryCategory")
        self.category_combo.setAccessibleName(_tr("队列条目的副本分类", "Queue entry category"))
        self.category_combo.addItems(list(training_options.SUPPORTED_CATEGORIES))
        self.category_combo.currentIndexChanged.connect(self._on_category_changed)
        layout.addWidget(self.category_combo, 1)

        self.dungeon_combo = ComboBox(parent=self)
        self.dungeon_combo.setObjectName("trainingQueueEntryDungeon")
        self.dungeon_combo.setAccessibleName(_tr("队列条目的具体副本", "Queue entry dungeon"))
        layout.addWidget(self.dungeon_combo, 1)

        self.rounds_input = NumberBox(
            training_queue.QUEUE_MIN_ROUNDS,
            training_queue.QUEUE_MIN_ROUNDS,
            training_queue.QUEUE_MAX_ROUNDS,
            1, 0, self,
        )
        self.rounds_input.setObjectName("trainingQueueEntryRounds")
        self.rounds_input.setAccessibleName(_tr("队列条目的场数", "Queue entry runs"))
        self.rounds_input.setFixedWidth(126)
        layout.addWidget(self.rounds_input)

        self.up_button = self._action_button(
            "chevron-up", "trainingQueueEntryUp", _tr("上移条目", "Move entry up"))
        self.down_button = self._action_button(
            "chevron-down", "trainingQueueEntryDown", _tr("下移条目", "Move entry down"))
        self.remove_button = self._action_button(
            "x", "trainingQueueEntryRemove", _tr("删除条目", "Remove entry"))
        layout.addWidget(self.up_button)
        layout.addWidget(self.down_button)
        layout.addWidget(self.remove_button)

        self._select_category(item.category)
        self._populate_dungeons(item.dungeon)
        self.rounds_input.setValue(item.rounds)

    def _action_button(self, icon: str, object_name: str, tip: str) -> Button:
        button = Button(icon=icon, variant="subtle", size="small", parent=self)
        button.setObjectName(object_name)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        return button

    def _select_category(self, category: str) -> None:
        index = self.category_combo.findText(category)
        if index < 0:
            index = 0
        self.category_combo.blockSignals(True)
        try:
            self.category_combo.setCurrentIndex(index)
        finally:
            self.category_combo.blockSignals(False)

    def _populate_dungeons(self, selected: str = "") -> None:
        category = str(self.category_combo.currentText())
        dungeons = training_options.dungeons_in(category)
        self.dungeon_combo.blockSignals(True)
        try:
            self.dungeon_combo.clear()
            self.dungeon_combo.addItems(list(dungeons))
            index = self.dungeon_combo.findText(selected)
            if index < 0:
                index = 0
            self.dungeon_combo.setCurrentIndex(index)
        finally:
            self.dungeon_combo.blockSignals(False)

    def _on_category_changed(self, _index: int) -> None:
        self._populate_dungeons()

    def set_position(self, index: int, total: int) -> None:
        self.position_label.setText(str(index + 1))
        self.up_button.setEnabled(index > 0)
        self.down_button.setEnabled(index < total - 1)

    def item(self) -> training_queue.QueueItem:
        return training_queue.QueueItem(
            category=str(self.category_combo.currentText()),
            dungeon=str(self.dungeon_combo.currentText()),
            rounds=int(self.rounds_input.value()),
        )


class TrainingQueueDialog(QDialog):
    """Edit the ordered queue as a list of rows instead of a label catalog."""

    def __init__(self, parent=None, *, items=(), invalid: bool = False):
        super().__init__(parent)
        self.setObjectName("trainingQueueDialog")
        self.setWindowTitle(_tr("编辑历练队列", "Edit training queue"))
        self.resize(840, 560)
        self._rows: list[QueueEntryRow] = []
        self._invalid = bool(invalid)
        self._build_ui()
        for item in items:
            self._append_row(item)
        self._refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(10)
        root.addWidget(Label(
            _tr("编辑历练队列", "Edit training queue"), "title", self, word_wrap=True))
        self.intro_label = Label(
            _tr(
                "条目按从上到下的顺序执行。每条直接选择副本分类、具体副本和 1–8 场；"
                "最多 8 条，可以重复。整队共用同一份精力预算、预留精力、领奖倍率和战斗超时。",
                "Entries run from top to bottom. For each entry, pick a category, a dungeon "
                "and 1–8 runs; up to 8 entries are allowed, duplicates included. The whole "
                "queue shares the stamina budget, reserve, claim multiplier and combat timeout.",
            ),
            "secondary", self, word_wrap=True,
        )
        root.addWidget(self.intro_label)

        self.notice_label = Label(
            _tr(
                "原队列条目无效，未载入；保存后将用这里的新列表替换。",
                "The existing queue entries were invalid and were not loaded; saving replaces "
                "them with this list.",
            ),
            "secondary", self, word_wrap=True,
        )
        self.notice_label.setObjectName("trainingQueueNotice")
        self.notice_label.setVisible(self._invalid)
        root.addWidget(self.notice_label)

        header = QWidget(self)
        header.setObjectName("trainingQueueHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 4, 4, 0)
        header_layout.setSpacing(8)
        position_header = Label("", "caption", header)
        position_header.setFixedWidth(22)
        header_layout.addWidget(position_header)
        header_layout.addWidget(Label(_tr("分类", "Category"), "caption", header), 1)
        header_layout.addWidget(Label(_tr("副本", "Dungeon"), "caption", header), 1)
        runs_header = Label(_tr("场数", "Runs"), "caption", header)
        runs_header.setFixedWidth(126)
        runs_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(runs_header)
        actions_header = Label("", "caption", header)
        actions_header.setFixedWidth(106)
        header_layout.addWidget(actions_header)
        root.addWidget(header)

        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("trainingQueueScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.host = QWidget(self.scroll)
        self.host.setObjectName("trainingQueueHost")
        self.list_layout = QVBoxLayout(self.host)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.empty_label = Label(
            _tr(
                "队列为空。点击“添加副本”创建第一条。",
                "The queue is empty. Click “Add dungeon” to create the first entry.",
            ),
            "secondary", self.host, word_wrap=True,
        )
        self.empty_label.setObjectName("trainingQueueEmpty")
        self.list_layout.addWidget(self.empty_label)
        self.scroll.setWidget(self.host)
        root.addWidget(self.scroll, 1)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.add_button = Button(
            _tr("添加副本", "Add dungeon"), icon="plus",
            variant="tonal", size="small", parent=self,
        )
        self.add_button.setObjectName("trainingQueueAdd")
        self.add_button.clicked.connect(self._add_entry)
        self.count_label = Label("", "secondary", self)
        self.count_label.setObjectName("trainingQueueCount")
        controls.addWidget(self.add_button)
        controls.addStretch(1)
        controls.addWidget(self.count_label)
        root.addLayout(controls)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.cancel_button = Button(
            _tr("取消", "Cancel"), variant="secondary", size="small", parent=self)
        self.cancel_button.setObjectName("trainingQueueCancel")
        self.cancel_button.clicked.connect(self.reject)
        self.ok_button = Button(
            _tr("保存队列", "Save queue"), variant="primary", size="small", parent=self)
        self.ok_button.setObjectName("trainingQueueSave")
        self.ok_button.setDefault(True)
        self.ok_button.clicked.connect(self.accept)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.ok_button)
        root.addLayout(footer)

    def rows(self) -> list[QueueEntryRow]:
        return list(self._rows)

    def items(self) -> list[training_queue.QueueItem]:
        return [row.item() for row in self._rows]

    def _add_entry(self) -> None:
        category = training_options.SUPPORTED_CATEGORIES[0]
        self._append_row(training_queue.QueueItem(
            category=category,
            dungeon=training_options.dungeons_in(category)[0],
            rounds=training_queue.QUEUE_MIN_ROUNDS,
        ))

    def _append_row(self, item) -> QueueEntryRow | None:
        if len(self._rows) >= training_queue.QUEUE_MAX_ITEMS:
            return None
        row = QueueEntryRow(item, self.host)
        row.up_button.clicked.connect(lambda _checked=False, r=row: self._move_row(r, -1))
        row.down_button.clicked.connect(lambda _checked=False, r=row: self._move_row(r, 1))
        row.remove_button.clicked.connect(lambda _checked=False, r=row: self._remove_row(r))
        # Keep the empty-state label last so rows always start at the top.
        self.list_layout.insertWidget(self.list_layout.count() - 1, row)
        self._rows.append(row)
        self._refresh()
        return row

    def _move_row(self, row: QueueEntryRow, delta: int) -> None:
        if row not in self._rows:
            return
        index = self._rows.index(row)
        target = index + delta
        if target < 0 or target >= len(self._rows):
            return
        self._rows.pop(index)
        self._rows.insert(target, row)
        self.list_layout.removeWidget(row)
        self.list_layout.insertWidget(target, row)
        self._refresh()

    def _remove_row(self, row: QueueEntryRow) -> None:
        if row not in self._rows:
            return
        self._rows.remove(row)
        self.list_layout.removeWidget(row)
        row.setParent(None)
        row.deleteLater()
        self._refresh()

    def _refresh(self) -> None:
        total = len(self._rows)
        for index, row in enumerate(self._rows):
            row.set_position(index, total)
        self.empty_label.setVisible(not self._rows)
        self.add_button.setEnabled(total < training_queue.QUEUE_MAX_ITEMS)
        self.count_label.setText(_tr(
            "{count} / {limit} 条", "{count} / {limit} entries",
        ).format(count=total, limit=training_queue.QUEUE_MAX_ITEMS))
