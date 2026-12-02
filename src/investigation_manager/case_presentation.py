from typing import Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QTimer, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLineEdit,
    QMessageBox, QPushButton, QTableView, QVBoxLayout, QWidget,
)

from .case_dialogs import CaseDetailDialog, CaseForm, StatusDialog, TypeDialog, plain_label
from .case_domain import (
    PRIORITIES, STATUSES, CaseCursor, CaseDetail, CaseDraft, CaseEvent, CaseFilters, CasePage, CaseSummary,
    CaseType, display_time, display_value,
)
from .errors import ManagerError
from .workspace import Workspace


class CaseTableModel(QAbstractTableModel):
    HEADINGS = ("Ghim", "Mã hồ sơ", "Tên hồ sơ", "Loại", "Trạng thái", "Ưu tiên", "Ngày nhận", "Cập nhật")

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.rows: tuple[CaseSummary, ...] = ()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADINGS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEADINGS[section]
        return super().headerData(section, orientation, role)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        row = self.rows[index.row()]
        return (
            "Có" if row.pinned else "", row.code, row.title, row.type_name, STATUSES[row.status],
            PRIORITIES[row.priority], display_value(row.received_on), display_time(row.updated_at),
        )[index.column()]

    def replace(self, page: CasePage) -> None:
        self.beginResetModel()
        self.rows = page.rows
        self.endResetModel()


class CaseBrowser(QWidget):
    def __init__(self, workspace: Workspace, submit: Callable, parent: QWidget | None = None, *,
                 open_deadlines: Callable[[str], None] | None = None,
                 open_work: Callable[[str], None] | None = None) -> None:
        super().__init__(parent)
        self.workspace = workspace
        self.submit = submit
        self.open_deadlines = open_deadlines
        self.open_work = open_work
        self.working = False
        self.focus_on_load = False
        self.create_on_load = False
        self.types: tuple[CaseType, ...] = ()
        self.cursors: list[CaseCursor | None] = [None]
        self.next_cursor: CaseCursor | None = None
        self.page = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)
        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setAccessibleName("Tìm kiếm hồ sơ")
        self.search.setPlaceholderText("Tìm mã, số thụ lý, tên, loại hoặc thẻ")
        self.search.setMaxLength(160)
        search_row.addWidget(self.search, 1)
        self.create_button = self._button(search_row, "Thêm hồ sơ…", lambda: self._edit())
        self._button(search_row, "Danh mục loại…", self._manage_types)
        outer.addLayout(search_row)

        filter_row = QHBoxLayout()
        self.type_box = self._filter(filter_row, "Loại", (("Tất cả", None),))
        self.status = self._filter(filter_row, "Trạng thái", (("Tất cả", None), *((label, key) for key, label in STATUSES.items())))
        self.priority = self._filter(filter_row, "Ưu tiên", (("Tất cả", None), *((label, key) for key, label in PRIORITIES.items())))
        outer.addLayout(filter_row)
        view_row = QHBoxLayout()
        self.visibility = self._filter(view_row, "Hiển thị", (("Đang quản lý", "open"), ("Đã lưu trữ", "archived"), ("Tất cả hồ sơ", "all")))
        self.sort = self._filter(view_row, "Sắp xếp", (
            ("Ưu tiên", "priority"), ("Hạn gần nhất", "deadline"),
            ("Cập nhật mới nhất", "updated"), ("Tiếp nhận mới nhất", "received"),
        ))
        self._button(view_row, "Áp dụng", self.refresh)
        outer.addLayout(view_row)

        self.table = QTableView()
        self.model = CaseTableModel(self.table)
        self.table.setModel(self.model)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for column, width in ((0, 45), (1, 95), (3, 140), (4, 125), (5, 90), (6, 100), (7, 135)):
            self.table.setColumnWidth(column, width)
        self.table.activated.connect(self._from_index)
        outer.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.feedback = plain_label("Đang tải hồ sơ…")
        footer.addWidget(self.feedback, 1)
        self.previous = self._button(footer, "Trang trước", self._prev)
        self.following = self._button(footer, "Trang sau", self._next)
        self.open_button = self._button(footer, "Mở chi tiết", lambda: self._from_index(self.table.currentIndex()))
        outer.addLayout(footer)
        self.table.selectionModel().selectionChanged.connect(lambda: self.open_button.setEnabled(self.table.currentIndex().isValid()))
        self._update_navigation()

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(220)
        self.debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda: self.debounce.start())
        self.search.returnPressed.connect(self.refresh)
        for field in (self.type_box, self.status, self.priority, self.visibility, self.sort):
            field.currentIndexChanged.connect(lambda: self.debounce.start())

    @staticmethod
    def _button(layout: QHBoxLayout, label: str, handler: Callable) -> QPushButton:
        button = QPushButton(label)
        button.clicked.connect(handler)
        layout.addWidget(button)
        return button

    @staticmethod
    def _filter(layout: QHBoxLayout, label: str, options: tuple) -> QComboBox:
        form = QFormLayout()
        combo = QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(9)
        combo.setAccessibleName(label)
        for text, value in options:
            combo.addItem(text, value)
        form.addRow(label, combo)
        layout.addLayout(form, 1)
        return combo

    @property
    def service(self):
        if self.workspace.cases is None:
            raise ManagerError("Workspace đã khóa.")
        return self.workspace.cases

    def _run(self, operation: Callable, complete: Callable, failure: Callable | None = None) -> None:
        if self.working:
            return
        self.working = True
        self.debounce.stop()
        focused = QApplication.focusWidget()
        restore_focus = focused is not None and self.isAncestorOf(focused)
        self.setEnabled(False)
        self.feedback.setText("Đang xử lý…")

        def finished(value, error: str | None) -> None:
            self.working = False
            self.setEnabled(True)
            if restore_focus:
                focused.setFocus()
            if error is None:
                self.feedback.setText(f"Trang {self.page + 1} · {len(self.model.rows)} hồ sơ")
                complete(value)
            else:
                self.feedback.setText(error)
                if failure is not None:
                    failure(error)

        self.submit(operation, finished)

    def initialize(self) -> None:
        self._run(lambda: self.service.list_types(), self._types_loaded)

    def _types_loaded(self, types: tuple[CaseType, ...]) -> None:
        self.types = types
        previous = self.type_box.currentData()
        self.type_box.blockSignals(True)
        self.type_box.clear()
        self.type_box.addItem("Tất cả", None)
        for item in types:
            self.type_box.addItem(item.name + ("" if item.enabled else " (ngừng dùng)"), item.id)
        self.type_box.setCurrentIndex(max(0, self.type_box.findData(previous)))
        self.type_box.blockSignals(False)
        self.refresh()

    def _criteria(self) -> CaseFilters:
        return CaseFilters(
            query=self.search.text(), type_id=self.type_box.currentData(), status=self.status.currentData(),
            priority=self.priority.currentData(), visibility=self.visibility.currentData(), sort=self.sort.currentData(),
        )

    def refresh(self) -> None:
        if self.working:
            self.debounce.start()
            return
        self.debounce.stop()
        self._load(0, [None])

    def _load(self, page: int, cursors: list[CaseCursor | None]) -> None:
        conditions = self._criteria()

        def loaded(result: CasePage) -> None:
            self.page, self.cursors, self.next_cursor = page, cursors, result.next_cursor
            self.model.replace(result)
            self._update_navigation()
            self.feedback.setText(f"Trang {page + 1} · {len(result.rows)} hồ sơ" if result.rows else "Không có hồ sơ khớp bộ lọc.")
            if self.focus_on_load:
                self.focus_on_load = False
                self.search.setFocus()
            if self.create_on_load:
                self.create_on_load = False
                self._edit()

        self._run(lambda: self.service.list_cases(conditions, cursors[page]), loaded)

    def _prev(self) -> None:
        if self.debounce.isActive():
            self.refresh()
        elif self.page:
            self._load(self.page - 1, self.cursors)

    def _next(self) -> None:
        if self.debounce.isActive():
            self.refresh()
        elif self.next_cursor is not None:
            self._load(self.page + 1, self.cursors[:self.page + 1] + [self.next_cursor])

    def _update_navigation(self) -> None:
        self.previous.setEnabled(self.page > 0)
        self.following.setEnabled(self.next_cursor is not None)
        self.open_button.setEnabled(self.table.currentIndex().isValid())

    def _from_index(self, index: QModelIndex) -> None:
        if self.debounce.isActive():
            self.refresh()
        elif index.isValid() and not self.working:
            self._open(self.model.rows[index.row()].id)

    def _open(self, case_id: str, before: int | None = None) -> None:
        self._run(lambda: self.service.detail(case_id, before), lambda data: self._present(*data, older_page=before is not None))

    def _present(self, record: CaseDetail, events: tuple[CaseEvent, ...], has_older: bool, *, older_page: bool) -> None:
        dialog = CaseDetailDialog(self, record, events, has_older, older_page=older_page,
                                  show_deadlines=self.open_deadlines is not None, show_work=self.open_work is not None)
        result = dialog.exec()
        action = dialog.action
        dialog.deleteLater()
        if result != QDialog.DialogCode.Accepted:
            return
        if action == "deadlines" and self.open_deadlines is not None:
            self.open_deadlines(record.draft.code)
        elif action == "work" and self.open_work is not None:
            self.open_work(record.draft.code)
        elif action == "edit":
            self._edit(record)
        elif action == "status":
            self._change_status(record)
        elif action == "pin":
            self._run(lambda: self.service.set_pinned(record, not record.pinned), lambda _: self.refresh())
        elif action == "archive":
            confirm = QMessageBox.question(
                self, "Lưu trữ hồ sơ", "Chuyển hồ sơ khỏi danh sách đang quản lý?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
            )
            if confirm == QMessageBox.StandardButton.Yes:
                self._run(lambda: self.service.set_archived(record, True), lambda _: self.refresh())
        elif action == "restore":
            self._run(lambda: self.service.set_archived(record, False), lambda _: self.refresh())
        elif action == "older":
            self._open(record.id, events[-1].id)
        elif action == "latest":
            self._open(record.id)

    def _edit(self, record: CaseDetail | None = None, draft: CaseDraft | None = None, error: str = "") -> None:
        pending_search = self.debounce.isActive()
        self.debounce.stop()
        dialog = CaseForm(self, self.types, record, draft, error)
        result = dialog.exec()
        entered = dialog.result_draft
        dialog.deleteLater()
        if result == QDialog.DialogCode.Accepted and entered is not None:
            self._run(
                lambda: self.service.save(entered, record),
                lambda _: self.refresh(),
                lambda issue: self._edit(record, entered, issue),
            )
        elif pending_search and self.isVisible():
            self.refresh()

    def _change_status(self, record: CaseDetail) -> None:
        dialog = StatusDialog(self, record)
        result = dialog.exec()
        change = dialog.change
        dialog.deleteLater()
        if result == QDialog.DialogCode.Accepted and change is not None:
            self._run(lambda: self.service.transition(record, *change), lambda _: self.refresh())

    def _manage_types(self) -> None:
        dialog = TypeDialog(self, self.types)
        result = dialog.exec()
        change = dialog.change
        dialog.deleteLater()
        if result == QDialog.DialogCode.Accepted and change is not None:
            self._run(lambda: self.service.save_type(*change), lambda _: self.initialize())
