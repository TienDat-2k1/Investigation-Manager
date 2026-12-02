from datetime import date, datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from .case_domain import (
    EVENT_LABELS, FIELD_LABELS, PRIORITIES, REPORT_GROUPS, STATUSES, TEXT_LIMITS, TRANSITIONS,
    CaseDetail, CaseDraft, CaseEvent, CaseType, display_time, display_value,
)
from .errors import ManagerError


def plain_label(text: str, *, selectable: bool = False) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if selectable:
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    return label


def scroll_widget(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setObjectName("formScroll")
    viewport = scroll.viewport()
    viewport.setObjectName("formScrollViewport")
    widget.setObjectName("formScrollBody")
    for surface in (viewport, widget):
        surface.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    return scroll


def form_buttons(layout: QVBoxLayout, save: str, dialog: QDialog) -> QLabel:
    error = plain_label("")
    error.setProperty("role", "error")
    layout.addWidget(error)
    buttons = QDialogButtonBox()
    buttons.addButton(save, QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.addButton("Hủy", QDialogButtonBox.ButtonRole.RejectRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return error


def input_date(text: str, label: str) -> date:
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ManagerError(f"{label} cần theo định dạng ngày/tháng/năm.") from None


class CaseForm(QDialog):
    def __init__(
        self, parent: QWidget, types: tuple[CaseType, ...],
        current: CaseDetail | None, draft: CaseDraft | None = None, error: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chỉnh sửa hồ sơ" if current else "Thêm hồ sơ")
        self.resize(650, 590)
        layout = QVBoxLayout(self)
        body = QWidget()
        fields = QFormLayout(body)
        fields.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        fields.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.inputs: dict[str, QLineEdit | QPlainTextEdit] = {}
        draft = draft or (current.draft if current else None)
        self.type_box = QComboBox()
        self.type_box.addItem("Chọn loại hồ sơ", None)
        original_type = current.draft.type_id if current else None
        for item in types:
            if item.enabled or item.id == original_type:
                self.type_box.addItem(item.name if item.enabled else f"{item.name} (ngừng dùng)", item.id)
        if draft:
            self.type_box.setCurrentIndex(max(0, self.type_box.findData(draft.type_id)))
        self.priority = QComboBox()
        for value, name in PRIORITIES.items():
            self.priority.addItem(name, value)
        self.priority.setCurrentIndex(self.priority.findData(draft.priority if draft else 2))

        for field, label in FIELD_LABELS.items():
            if field == "type_id":
                fields.addRow(f"{label} *", self.type_box)
                continue
            if field == "priority":
                fields.addRow(label, self.priority)
                continue
            value = getattr(draft, field, None)
            if field in ("summary", "direction", "notes"):
                edit = QPlainTextEdit(value or "")
                edit.setFixedHeight(77)
            else:
                edit = QLineEdit()
                if field in TEXT_LIMITS:
                    edit.setMaxLength(TEXT_LIMITS[field])
                if field in ("received_on", "assigned_on"):
                    edit.setPlaceholderText("ngày/tháng/năm")
                    if field == "received_on" and not draft:
                        value = date.today()
                    if value:
                        edit.setText(display_value(value))
                elif field == "tags":
                    edit.setMaxLength(1050)
                    edit.setPlaceholderText("Phân cách các thẻ bằng dấu phẩy")
                    edit.setText(", ".join(value or ()))
                else:
                    edit.setText(value or "")
            self.inputs[field] = edit
            marker = " *" if field in ("code", "title", "received_on") else ""
            fields.addRow(f"{label}{marker}", edit)
        layout.addWidget(scroll_widget(body))
        self.error = form_buttons(layout, "Lưu hồ sơ", self)
        self.error.setText(error)
        self.result_draft: CaseDraft | None = None
        self.inputs["code"].setFocus()

    def _text(self, field: str) -> str:
        widget = self.inputs[field]
        return widget.text() if isinstance(widget, QLineEdit) else widget.toPlainText()

    def accept(self) -> None:
        try:
            type_id = self.type_box.currentData()
            if type_id is None:
                raise ManagerError("Hãy chọn loại hồ sơ.")
            assigned = self._text("assigned_on").strip()
            self.result_draft = CaseDraft(
                **{field: self._text(field) for field in TEXT_LIMITS},
                type_id=type_id, received_on=input_date(self._text("received_on"), "Ngày tiếp nhận"),
                assigned_on=input_date(assigned, "Ngày phân công") if assigned else None,
                priority=self.priority.currentData(),
                tags=tuple(tag for tag in self._text("tags").split(",") if tag.strip()),
            ).clean()
        except ManagerError as error:
            self.error.setText(str(error))
        else:
            super().accept()


class CaseDetailDialog(QDialog):
    def __init__(
        self, parent: QWidget, record: CaseDetail, history: tuple[CaseEvent, ...], has_older: bool, *,
        older_page: bool = False, show_deadlines: bool = False, show_work: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chi tiết hồ sơ")
        self.resize(710, 570)
        self.action: str | None = None
        outer = QVBoxLayout(self)
        draft = record.draft
        heading = plain_label(f"{draft.code} · {draft.title}", selectable=True)
        heading.setObjectName("detailTitle")
        outer.addWidget(heading)
        status = STATUSES[record.status]
        if record.archived_at:
            status += " · Đã lưu trữ"
        outer.addWidget(plain_label(status))
        tabs = QTabWidget()
        outer.addWidget(tabs, 1)

        overview = QWidget()
        form = QFormLayout(overview)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for field, label in FIELD_LABELS.items():
            if field not in ("code", "title", "notes"):
                value = {
                    "type_id": record.type_name, "priority": PRIORITIES[draft.priority],
                }.get(field, getattr(draft, field))
                form.addRow(label, plain_label(display_value(value), selectable=True))
        form.addRow("Ngày kết thúc", plain_label(display_value(record.closed_on)))
        form.addRow("Cập nhật", plain_label(display_time(record.updated_at)))
        tabs.addTab(scroll_widget(overview), "Tổng quan")
        notes = QPlainTextEdit(draft.notes)
        notes.setReadOnly(True)
        notes.setPlaceholderText("Chưa có ghi chú")
        tabs.addTab(notes, "Ghi chú")

        history_tab = QWidget()
        history_layout = QVBoxLayout(history_tab)
        lines = [
            f"{EVENT_LABELS.get(event.kind, event.kind)} · {display_value(event.occurred_on)}\n"
            f"Ghi vào hệ thống: {display_time(event.recorded_at)}"
            + (f"\n{event.detail}" if event.detail else "")
            for event in history
        ]
        events = QPlainTextEdit("\n\n".join(lines))
        events.setReadOnly(True)
        events.setPlaceholderText("Chưa có sự kiện")
        events.setAccessibleName("Lịch sử thay đổi của hồ sơ")
        history_layout.addWidget(events)
        history_actions = QHBoxLayout()
        if older_page:
            self.add_action(history_actions, "Mới nhất", "latest")
        if has_older:
            self.add_action(history_actions, "Xem cũ hơn", "older")
        history_actions.addStretch()
        history_layout.addLayout(history_actions)
        tabs.addTab(history_tab, "Lịch sử thay đổi")
        if older_page:
            tabs.setCurrentWidget(history_tab)

        actions = QHBoxLayout()
        if show_deadlines:
            self.add_action(actions, "Thời hạn…", "deadlines")
        if show_work:
            self.add_action(actions, "Công việc…", "work")
        if record.archived_at:
            self.add_action(actions, "Khôi phục hiển thị", "restore")
        else:
            self.add_action(actions, "Chỉnh sửa", "edit")
            self.add_action(actions, "Chuyển trạng thái…", "status")
            self.add_action(actions, "Bỏ ghim" if record.pinned else "Ghim", "pin")
            self.add_action(actions, "Lưu trữ…", "archive")
        actions.addStretch()
        close = QPushButton("Đóng")
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        outer.addLayout(actions)

    def add_action(self, layout: QHBoxLayout, label: str, action: str) -> None:
        button = QPushButton(label)
        button.clicked.connect(lambda: self.choose(action))
        layout.addWidget(button)

    def choose(self, action: str) -> None:
        self.action = action
        self.accept()


class StatusDialog(QDialog):
    def __init__(self, parent: QWidget, record: CaseDetail) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chuyển trạng thái hồ sơ")
        self.resize(490, 0)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.addRow("Hiện tại", plain_label(STATUSES[record.status]))
        self.target = QComboBox()
        for target in TRANSITIONS[record.status]:
            self.target.addItem(STATUSES[target], target)
        form.addRow("Chuyển sang", self.target)
        self.effective = QLineEdit(display_value(date.today()))
        self.effective.setPlaceholderText("ngày/tháng/năm")
        form.addRow("Ngày hiệu lực", self.effective)
        self.reason = QPlainTextEdit()
        self.reason.setFixedHeight(90)
        form.addRow("Lý do", self.reason)
        layout.addLayout(form)
        self.confirmation = None
        if record.status == "closed":
            self.confirmation = QCheckBox("Xác nhận mở lại hồ sơ đã kết thúc")
            layout.addWidget(self.confirmation)
        self.error = form_buttons(layout, "Xác nhận", self)
        self.change: tuple[str, date, str] | None = None

    def accept(self) -> None:
        try:
            day = input_date(self.effective.text(), "Ngày hiệu lực")
            reason = self.reason.toPlainText().strip()
            if not 1 <= len(reason) <= 1000:
                raise ManagerError("Lý do phải có từ 1 đến 1000 ký tự.")
            if self.confirmation is not None and not self.confirmation.isChecked():
                raise ManagerError("Hãy xác nhận thao tác mở lại.")
        except ManagerError as error:
            self.error.setText(str(error))
        else:
            self.change = (self.target.currentData(), day, reason)
            super().accept()


class TypeDialog(QDialog):
    def __init__(self, parent: QWidget, types: tuple[CaseType, ...]) -> None:
        super().__init__(parent)
        self.setWindowTitle("Danh mục loại hồ sơ")
        self.resize(450, 0)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.selection = QComboBox()
        self.selection.addItem("Thêm loại mới", None)
        for item in types:
            self.selection.addItem(item.name + ("" if item.enabled else " (ngừng dùng)"), item)
        form.addRow("Loại hồ sơ", self.selection)
        self.name = QLineEdit()
        self.name.setMaxLength(100)
        form.addRow("Tên", self.name)
        self.group = QComboBox()
        for code, label in REPORT_GROUPS.items():
            self.group.addItem(label, code)
        self.group.setCurrentIndex(self.group.findData("other"))
        form.addRow("Nhóm thống kê", self.group)
        self.enabled = QCheckBox("Cho phép dùng cho hồ sơ mới")
        self.enabled.setChecked(True)
        form.addRow(self.enabled)
        layout.addLayout(form)
        self.error = form_buttons(layout, "Lưu danh mục", self)
        self.selection.currentIndexChanged.connect(self.fill_type)
        self.change: tuple[str, str, bool, str | None] | None = None

    def fill_type(self, _: int) -> None:
        item = self.selection.currentData()
        self.name.setText(item.name if item else "")
        self.group.setCurrentIndex(self.group.findData(item.report_group if item else "other"))
        self.enabled.setChecked(item.enabled if item else True)

    def accept(self) -> None:
        name = self.name.text().strip()
        if not name:
            self.error.setText("Hãy nhập tên loại hồ sơ.")
            return
        item = self.selection.currentData()
        self.change = (name, self.group.currentData(), self.enabled.isChecked(), item.id if item else None)
        super().accept()
