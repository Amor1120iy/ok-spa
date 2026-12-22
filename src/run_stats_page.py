"""Read-only Run Statistics page.

The page only reads ``reports/run_stats/runs.json`` through
:mod:`src.run_stats`; it never starts a task, never writes game state and
never claims a reward.  Aggregates are grouped by task and scope, and any
amount the run could not observe stays ``None`` so the page can print
"unknown" instead of an estimate.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QSizePolicy, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, Card, Label
from ok.ui.qt.widget.CustomTab import CustomTab

from src import run_stats
from src.ui_text import tr as _tr

UNKNOWN = "—"


def _duration(value):
    if value is None:
        return UNKNOWN
    return f"{round(float(value), 1):g}s"


def _amounts(amounts):
    if not amounts:
        return UNKNOWN
    parts = []
    for name, amount in amounts.items():
        parts.append(f"{name}: {UNKNOWN}" if amount is None else f"{name}: {amount:g}")
    return "  ".join(parts)


def display_rows(records):
    """Return the table rows as plain lists; pure so tests need no widgets."""

    rows = []
    for group in run_stats.summarise(records):
        rows.append([
            group["task"] or UNKNOWN,
            group["scope"] or UNKNOWN,
            str(group["runs"]),
            str(group.get(run_stats.RESULT_COMPLETED, 0)),
            str(group.get(run_stats.RESULT_FAILED, 0)),
            str(group.get(run_stats.RESULT_STOPPED, 0)),
            _duration(group.get("avg_duration_s")),
            str(group.get("settled", 0)),
            _amounts(group.get("consumption")),
            _amounts(group.get("income")),
            ", ".join(group.get("unknown") or []) or "",
        ])
    return rows


class RunStatsPage(CustomTab):
    """A small custom tab that shows the local run history and exports it."""

    add_after_default_tabs = True

    @property
    def name(self):
        return _tr("运行统计", "Run Stats")

    def __init__(self, store=None):
        super().__init__()
        self.store = store if store is not None else run_stats.default_store()
        self._loaded = False
        self._build_ui()

    # -- construction ---------------------------------------------------------
    def _build_ui(self) -> None:
        self.content = QWidget(self.view)
        self.content.setObjectName("runStatsContent")
        self.content.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding,
        )
        self.vBoxLayout.addWidget(self.content, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        root.addWidget(Label(_tr("运行统计", "Run Stats"), "title", self.content))
        intro = Label(
            _tr(
                "每次任务运行会留下一条本地记录：任务、范围、开始与结束时间、结果、"
                "已核销领奖次数，以及已知的消耗与收益。这里只读，不会启动任务，也不会领奖或消费。"
                "无法观察到的数值显示为「—」而不是估算值；导出 CSV 不含账号、UID、"
                "识别原文、个人路径与截图。",
                "Each task run leaves one local row: task, scope, start and end time, "
                "result, settled reward claims, and the known consumption and income. "
                "This page is read-only: it never starts a task and never claims or spends "
                "anything. Amounts the run could not observe show as \u2014 instead of an "
                "estimate, and the CSV export contains no account, UID, recognised text, "
                "personal paths or screenshots.",
            ),
            "secondary", self.content, word_wrap=True,
        )
        intro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(intro)

        actions = QWidget(self.content)
        bar = QHBoxLayout(actions)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(8)
        self.refresh_button = Button(_tr("刷新", "Refresh"), parent=actions)
        self.refresh_button.setObjectName("runStatsRefresh")
        self.refresh_button.clicked.connect(self.refresh)
        self.export_button = Button(_tr("导出 CSV", "Export CSV"), parent=actions)
        self.export_button.setObjectName("runStatsExport")
        self.export_button.clicked.connect(self.export)
        bar.addWidget(self.refresh_button)
        bar.addWidget(self.export_button)
        self.status = Label("", "secondary", actions, word_wrap=True)
        self.status.setObjectName("runStatsStatus")
        bar.addWidget(self.status, 1)
        root.addWidget(actions)

        self.card = Card(self.content)
        self.card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        self.table = QTableWidget(0, len(_COLUMNS), self.card)
        self.table.setObjectName("runStatsTable")
        self.table.setHorizontalHeaderLabels([_tr(zh, en) for zh, en in _COLUMNS])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        card_layout.addWidget(self.table, 1)
        root.addWidget(self.card, 1)

    # -- data -----------------------------------------------------------------
    def refresh(self) -> None:
        rows = display_rows(self.store.records())
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            for column, text in enumerate(row):
                item = QTableWidgetItem(str(text))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled
                              | Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(index, column, item)
        self._loaded = True
        if rows:
            self.status.setText(
                _tr("共 {n} 组记录", "{n} group(s)").format(n=len(rows))
            )
        else:
            self.status.setText(_tr("还没有运行记录", "No runs recorded yet"))

    def export(self):
        """Write the CSV next to the store and report where it went."""

        target = run_stats.export_default(self.store)
        if target is None:
            self.status.setText(_tr("导出失败：目录不可写", "Export failed: folder is not writable"))
            return None
        self.status.setText(
            _tr("已导出 {name}", "Exported {name}").format(name=Path(target).name)
        )
        return target

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:
            self.refresh()


_COLUMNS = (
    ("任务", "Task"),
    ("范围", "Scope"),
    ("次数", "Runs"),
    ("完成", "Done"),
    ("失败", "Failed"),
    ("停止", "Stopped"),
    ("平均耗时", "Avg time"),
    ("已核销", "Settled"),
    ("消耗", "Consumed"),
    ("收益", "Income"),
    ("未知项", "Unknown"),
)
