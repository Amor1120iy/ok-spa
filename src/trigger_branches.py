"""Nest existing task rows inside the main Tasks page's Triggers section."""

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QToolButton, QVBoxLayout, QWidget

from ok.ui.qt.tasks.tasks_page import _app_tr, communicate


class TriggerBranches(QObject):
    def __init__(self, page):
        super().__init__(page)
        self.section = page.trigger_section
        self.branches = {}
        # TasksPage has already connected its native row rebuild to this signal.
        communicate.task_list_updated.connect(self.refresh)
        self.refresh()

    def refresh(self):
        layout = self.section.rows_layout
        groups = {}
        for row in self.section.rows:
            if name := getattr(row.task, 'trigger_branch', None):
                groups.setdefault(name, []).append(row)

        for name in self.branches.keys() - groups.keys():
            branch = self.branches.pop(name)
            layout.removeWidget(branch)
            branch.hide()
            branch.deleteLater()

        for name, rows in groups.items():
            branch = self.branches.get(name)
            if branch is None:
                branch = self.branches[name] = TriggerBranch(_app_tr(name))
                layout.insertWidget(layout.indexOf(rows[0]), branch)
            for row in rows:
                branch.rows.addWidget(row)


class TriggerBranch(QWidget):
    def __init__(self, title):
        super().__init__()
        self.header = QToolButton()
        self.header.setText(title)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setAccessibleName(title)
        self.header.setCheckable(True)
        self.header.setChecked(True)

        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(14, 0, 0, 0)
        self.rows.setSpacing(2)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.header, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.body)
        self.header.toggled.connect(self.set_expanded)
        self.set_expanded(True)

    def set_expanded(self, expanded):
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.body.setVisible(expanded)
