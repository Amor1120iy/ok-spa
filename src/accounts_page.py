"""Settings page for the optional saved-login account rotation.

The page edits ``configs/accounts.json`` through :mod:`src.accounts` and shows
the risk note that rotation is opt-in.  It never stores a password or a
verification code, and it only ever displays masked phone numbers and masked
UIDs.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QSizePolicy,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ok.ui.qt.kit import Button, Card, Label
from ok.ui.qt.widget.CustomTab import CustomTab

from src import accounts
from src.ui_text import tr as _tr

logger = logging.getLogger(__name__)

_COLUMNS = (
    ("label", "账号", "Account"),
    ("phone", "手机号前 3 后 4", "Phone (first 3 / last 4)"),
    ("uid", "UID（脱敏）", "UID (masked)"),
    ("profile", "方案", "Profile"),
    ("goals", "培养目标", "Training goals"),
)


class AccountsPage(CustomTab):
    """List, reorder and enable the optional saved-login rotation."""

    name = _tr("多账号", "Accounts")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.book = accounts.AccountBook()
        self._entries: list[accounts.AccountEntry] = []
        self._enabled = False
        self._build_ui()
        self._load()

    # -- layout --------------------------------------------------------------
    def _build_ui(self) -> None:
        # CustomTab only provides ``view``/``vBoxLayout``; the page's widgets
        # live in its own content widget (same layout as the other custom tabs).
        self.content = QWidget(self.view)
        self.content.setObjectName("accountsContent")
        self.content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.vBoxLayout.addWidget(self.content, 1)
        root = QVBoxLayout(self.content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        intro = Label(
            _tr(
                "只通过游戏内已保存的登录列表切换账号：按手机号前 3 位与后 4 位识别，"
                "进入大世界后核对 UID 再加载该账号的方案与培养目标。"
                "本功能默认关闭，不会保存或输入密码、验证码，也不会绕过游戏登录流程；"
                "多账号自动化可能涉及游戏用户协议与风控，请自行确认合规后再启用。",
                "Switches accounts only through the game's own saved-login list: it matches the "
                "first three and last four digits of the phone number, then verifies the UID in "
                "the open world before loading that account's profile and training goals. "
                "This feature is off by default; it never stores or types a password or a "
                "verification code and never bypasses the game login flow. Multi-account "
                "automation may conflict with the game's terms or risk controls, so confirm "
                "that it is acceptable for you before enabling it.",
            ),
            "secondary", self.content, word_wrap=True,
        )
        intro.setObjectName("accountsIntro")
        intro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(intro)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.enable_box = QCheckBox(_tr("启用多账号轮换", "Enable account rotation"), self.content)
        self.enable_box.setObjectName("accountsEnabled")
        self.enable_box.toggled.connect(self._on_enabled)
        bar.addWidget(self.enable_box)
        bar.addStretch(1)
        self.add_button = Button(
            _tr("添加", "Add"), variant="subtle", size="small", parent=self.content,
        )
        self.add_button.setObjectName("accountsAdd")
        self.add_button.clicked.connect(self._on_add)
        self.edit_button = Button(
            _tr("编辑", "Edit"), variant="subtle", size="small", parent=self.content,
        )
        self.edit_button.setObjectName("accountsEdit")
        self.edit_button.clicked.connect(self._on_edit)
        self.remove_button = Button(
            _tr("删除", "Remove"), variant="subtle", size="small", parent=self.content,
        )
        self.remove_button.setObjectName("accountsRemove")
        self.remove_button.clicked.connect(self._on_remove)
        for button in (self.add_button, self.edit_button, self.remove_button):
            bar.addWidget(button)
        root.addLayout(bar)

        self.card = Card(self.content)
        self.card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        self.table = QTableWidget(0, len(_COLUMNS), self.card)
        self.table.setObjectName("accountsTable")
        self.table.setHorizontalHeaderLabels([_tr(zh, en) for _, zh, en in _COLUMNS])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        card_layout.addWidget(self.table)
        root.addWidget(self.card, 1)

        order_bar = QHBoxLayout()
        order_bar.setSpacing(8)
        self.up_button = Button(
            _tr("上移", "Move up"), variant="subtle", size="small", parent=self.content,
        )
        self.up_button.setObjectName("accountsUp")
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button = Button(
            _tr("下移", "Move down"), variant="subtle", size="small", parent=self.content,
        )
        self.down_button.setObjectName("accountsDown")
        self.down_button.clicked.connect(lambda: self._move(1))
        self.save_button = Button(
            _tr("保存", "Save"), variant="primary", parent=self.content,
        )
        self.save_button.setObjectName("accountsSave")
        self.save_button.clicked.connect(self._on_save)
        order_bar.addWidget(self.up_button)
        order_bar.addWidget(self.down_button)
        order_bar.addStretch(1)
        order_bar.addWidget(self.save_button)
        root.addLayout(order_bar)

        self.status_label = Label("", "secondary", self.content, word_wrap=True)
        self.status_label.setObjectName("accountsStatus")
        root.addWidget(self.status_label)

    # -- state ---------------------------------------------------------------
    def _load(self) -> None:
        try:
            state = self.book.load()
        except Exception as error:  # noqa: BLE001 - a broken book must not crash the page
            logger.warning(f"accounts page: could not load the book: {error}")
            self._entries = []
            self._enabled = False
            self._set_status(_tr(
                "无法读取账号文件，当前没有可用账号。",
                "The accounts file could not be read; no account is in use.",
            ))
            self._fill_table()
            return
        self._entries = list(state.entries)
        self._enabled = state.enabled
        self.enable_box.blockSignals(True)
        self.enable_box.setChecked(state.enabled)
        self.enable_box.blockSignals(False)
        if state.warning == "corrupt":
            self._set_status(_tr(
                "账号文件已损坏，原文件已备份；当前没有可用账号。",
                "The accounts file was corrupt; the original was backed up and no account is in use.",
            ))
        elif state.warning == "invalid":
            self._set_status(_tr(
                "账号文件内容无效，当前没有可用账号。",
                "The accounts file was invalid; no account is in use.",
            ))
        elif state.warning == "unreadable":
            self._set_status(_tr(
                "无法读取账号文件，当前没有可用账号。",
                "The accounts file could not be read; no account is in use.",
            ))
        else:
            self._set_status("")
        self._fill_table()

    def _fill_table(self) -> None:
        self.table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            values = (
                entry.label, entry.phone, entry.uid, entry.profile, entry.goals,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(row, column, item)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _selected(self) -> int:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return rows[0].row() if rows else -1

    def _on_enabled(self, checked: bool) -> None:
        self._enabled = bool(checked)
        if checked and not self._entries:
            self._set_status(_tr(
                "先添加至少一个账号再启用轮换。",
                "Add at least one account before enabling rotation.",
            ))

    def _on_add(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        label, ok = QInputDialog.getText(self.content, _tr("账号名称", "Account name"), _tr("名称", "Name"))
        if not ok or not label.strip():
            return
        prefix, ok = QInputDialog.getText(
            self.content, _tr("手机号前 3 位", "First 3 digits"), _tr("前 3 位", "First 3"),
        )
        if not ok:
            return
        suffix, ok = QInputDialog.getText(
            self.content, _tr("手机号后 4 位", "Last 4 digits"), _tr("后 4 位", "Last 4"),
        )
        if not ok:
            return
        uid, ok = QInputDialog.getText(
            self.content,
            _tr("UID（只保存脱敏值）", "UID (stored masked)"),
            _tr("UID", "UID"),
        )
        if not ok:
            return
        try:
            entry = accounts.normalize_entry({
                "label": label, "phone_prefix": prefix, "phone_suffix": suffix, "uid": uid,
            })
            self._entries = list(accounts.validate_entries([*self._entries, entry]))
        except accounts.AccountError as error:
            self._set_status(str(error))
            return
        self._fill_table()
        self._set_status(_tr("已添加，点击“保存”写入。", "Added; click Save to store it."))

    def _on_edit(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        row = self._selected()
        if row < 0:
            self._set_status(_tr("先选择一个账号。", "Select an account first."))
            return
        entry = self._entries[row]
        goals, ok = QInputDialog.getText(
            self.content, _tr("培养目标", "Training goals"),
            _tr("材料=数量，逗号分隔（留空表示不使用目标规划）", "material=amount, comma separated (empty disables goals)"),
            text=entry.goals,
        )
        if not ok:
            return
        profile, ok = QInputDialog.getItem(
            self.content, _tr("方案", "Profile"), _tr("方案", "Profile"),
            list(accounts.PROFILE_CHOICES),
            list(accounts.PROFILE_CHOICES).index(entry.profile), False,
        )
        if not ok:
            return
        self._entries[row] = entry.with_metadata(profile, goals.strip(), entry.inventory)
        self._fill_table()
        self._set_status(_tr("已修改，点击“保存”写入。", "Changed; click Save to store it."))

    def _on_remove(self) -> None:
        row = self._selected()
        if row < 0:
            self._set_status(_tr("先选择一个账号。", "Select an account first."))
            return
        del self._entries[row]
        self._fill_table()
        self._set_status(_tr("已删除，点击“保存”写入。", "Removed; click Save to store it."))

    def _move(self, delta: int) -> None:
        row = self._selected()
        target = row + delta
        if row < 0 or not 0 <= target < len(self._entries):
            return
        self._entries[row], self._entries[target] = self._entries[target], self._entries[row]
        self._fill_table()
        self.table.selectRow(target)

    def _on_save(self) -> None:
        try:
            self.book.save(
                self._entries, enabled=self._enabled,
                rotation=[entry.label for entry in self._entries],
            )
        except accounts.AccountError as error:
            self._set_status(str(error))
            return
        except Exception as error:  # noqa: BLE001 - a failed write must stay visible
            self._set_status(_tr(f"保存失败：{error}", f"Could not save: {error}"))
            return
        self._set_status(_tr("已保存。", "Saved."))

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self._load()
