import json
from datetime import date, timedelta
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHeaderView,
    QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .case_dialogs import form_buttons, input_date, plain_label, scroll_widget
from .case_domain import PRIORITIES
from .deadline_presentation import EntryDialog
from .work_domain import REPEATS, RESULT_STATES, SOURCES, TASK_STATES, period, today
from .work_service import PAGE_SIZE, event_label

WORK_MODES = {"tasks": "Công việc", "results": "Chờ kết quả", "calendar": "Lịch công tác", "timeline": "Nhật ký"}
DATE_HINT = "Nhập ngày theo dd/mm/yyyy. Các ô ngày có thể để trống khi nhãn ghi tùy chọn."
TASK_VIEWS = {"all": "Tất cả", "today": "Hôm nay", "upcoming": "Sắp tới", "overdue": "Quá hạn"}
CALENDAR_VIEWS = {"day": "Ngày", "week": "Tuần", "month": "Tháng", "agenda": "Agenda 30 ngày"}
TIMELINE_KINDS = {"manual_document": "Ban hành văn bản", "manual_note": "Ghi chú nghiệp vụ"}


def show_day(value: str | None) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y") if value else ""


def optional_day(value: str) -> date | None:
    return input_date(value, "Ngày") if value else None


def checklist_names(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(";") if item.strip())


def selected_ids(value: str) -> tuple[int, ...]:
    return tuple(int(item.strip()) for item in value.split(",") if item.strip())


class SelectionDialog(QDialog):
    def __init__(self, parent: QWidget, title: str, items: list[tuple[int, str, bool]], *, add_items: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(540, 420)
        outer = QVBoxLayout(self)
        body = QWidget()
        choices = QVBoxLayout(body)
        self.boxes = []
        for key, label, checked in items:
            box = QCheckBox(label)
            box.setChecked(checked)
            choices.addWidget(box)
            self.boxes.append((key, box))
        choices.addStretch()
        outer.addWidget(scroll_widget(body), 1)
        self.additions = QPlainTextEdit() if add_items else None
        if self.additions is not None:
            self.additions.setPlaceholderText("Thêm mục mới, mỗi dòng một mục")
            self.additions.setMaximumHeight(85)
            outer.addWidget(self.additions)
        form_buttons(outer, "Lưu", self)

    def selected(self) -> tuple[int, ...]:
        return tuple(key for key, box in self.boxes if box.isChecked())


class WorkPage(QWidget):
    def __init__(self, workspace, submit: Callable, *, mode: str, code: str = "", task_view: str = "all",
                 result_view: str = "waiting", open_task: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.workspace, self.submit, self.mode = workspace, submit, mode
        self.working = False
        self.page = 0
        self.rows: list[dict] = []
        self.open_task = open_task
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        filters = QHBoxLayout()
        self.code = QLineEdit(code)
        self.code.setPlaceholderText("Mã hồ sơ để lọc")
        self.code.setAccessibleName("Mã hồ sơ")
        self.code.setMaxLength(60)
        self.code.returnPressed.connect(self.refresh)
        filters.addWidget(self.code, 1)
        if mode == "tasks":
            self.view = self.combo(TASK_VIEWS)
            self.view.setCurrentIndex(self.view.findData(task_view))
            self.task_layout = self.combo({"table": "Bảng", "list": "Danh sách", "board": "Kanban"})
            filters.addWidget(self.view)
            filters.addWidget(self.task_layout)
            self.button(filters, "Thêm công việc…", self._task_form)
            self.button(filters, "Mẫu…", self._templates)
            headers = ("Mã việc", "Hồ sơ", "Tên công việc", "Ưu tiên", "Hạn", "Trạng thái")
        elif mode == "results":
            self.view = self.combo({**RESULT_STATES, "follow": "Cần đôn đốc", "all": "Tất cả"})
            self.view.setCurrentIndex(self.view.findData(result_view))
            filters.addWidget(self.view)
            self.button(filters, "Thêm yêu cầu…", self._result_form)
            headers = ("Hồ sơ", "Yêu cầu", "Hạn trả", "Dự kiến", "Đôn đốc", "Tình trạng")
        elif mode == "calendar":
            self.view = self.combo(CALENDAR_VIEWS)
            self.view.setCurrentIndex(self.view.findData("week"))
            self.source = self.combo({"all": "Mọi nguồn", **SOURCES})
            self.anchor = QLineEdit(show_day(today().isoformat()))
            self.anchor.setMaximumWidth(110)
            self.anchor.setAccessibleName("Ngày tham chiếu")
            self.anchor.returnPressed.connect(self.refresh)
            filters.addWidget(self.anchor)
            filters.addWidget(self.view)
            filters.addWidget(self.source)
            self.button(filters, "Thêm sự kiện…", lambda: self._calendar_form())
            headers = ("Ngày", "Giờ", "Sự kiện", "Nguồn", "Hồ sơ")
        else:
            self.since, self.until = QLineEdit(), QLineEdit()
            self.since.setPlaceholderText("Từ ngày")
            self.until.setPlaceholderText("Đến ngày")
            self.since.setAccessibleName("Từ ngày")
            self.until.setAccessibleName("Đến ngày")
            for field in (self.since, self.until):
                field.setMaximumWidth(105)
                field.returnPressed.connect(self.refresh)
                filters.addWidget(field)
            self.button(filters, "Ghi sự kiện…", self._manual_event)
            self.button(filters, "Xuất CSV…", self._export)
            headers = ("Hồ sơ", "Loại sự kiện", "Ngày diễn ra", "Giờ ghi UTC", "Nội dung")
        self.button(filters, "Xem", self.refresh)
        layout.addLayout(filters)
        self.feedback = plain_label("")
        layout.addWidget(self.feedback)

        self.stack = QStackedWidget()
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(2 if mode in ("tasks", "calendar") else 1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(lambda *_: self._inspect())
        self.stack.addWidget(self.table)
        if mode == "tasks":
            self.simple_list = QListWidget()
            self.simple_list.itemActivated.connect(lambda *_: self._inspect())
            self.stack.addWidget(self.simple_list)
            board = QWidget()
            columns = QHBoxLayout(board)
            self.board = []
            for name in TASK_STATES.values():
                column = QVBoxLayout()
                column.addWidget(plain_label(name))
                lane = QListWidget()
                lane.setMinimumWidth(132)
                lane.itemActivated.connect(lambda *_: self._inspect())
                lane.itemClicked.connect(lambda _, active=lane: self._select_lane(active))
                column.addWidget(lane)
                columns.addLayout(column, 1)
                self.board.append(lane)
            self.stack.addWidget(scroll_widget(board))
            self.task_layout.currentIndexChanged.connect(self.stack.setCurrentIndex)
        layout.addWidget(self.stack, 1)
        footer = QHBoxLayout()
        if mode == "calendar":
            self.button(footer, "Kỳ trước", lambda: self._shift_period(-1))
            self.button(footer, "Kỳ sau", lambda: self._shift_period(1))
        self.button(footer, "Mở chi tiết", self._inspect)
        footer.addStretch()
        self.previous = self.button(footer, "Trang trước", lambda: self._load(self.page - 1))
        self.following = self.button(footer, "Trang sau", lambda: self._load(self.page + 1))
        self.previous.setEnabled(False)
        self.following.setEnabled(False)
        layout.addLayout(footer)
        if mode != "timeline":
            self.view.currentIndexChanged.connect(self.refresh)
        if mode == "calendar":
            self.source.currentIndexChanged.connect(self.refresh)

    @staticmethod
    def button(layout, text: str, handler: Callable) -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(lambda: handler())
        layout.addWidget(button)
        return button

    @staticmethod
    def combo(options: dict) -> QComboBox:
        box = QComboBox()
        for key, label in options.items():
            box.addItem(label, key)
        return box

    @property
    def work(self):
        return self.workspace.work

    def run(self, operation: Callable, success: Callable) -> None:
        if self.working:
            return
        self.working = True
        self.setEnabled(False)
        self.feedback.setText("Đang xử lý…")

        def done(result, error):
            self.working = False
            self.setEnabled(True)
            if error:
                self.feedback.setText(error)
            else:
                self.feedback.setText("")
                success(result)
        self.submit(operation, done)

    def refresh(self) -> None:
        self._load(0)

    def _shift_period(self, direction: int) -> None:
        try:
            anchor = input_date(self.anchor.text(), "Ngày tham chiếu")
            since, until = period(anchor, self.view.currentData())
            target = since - timedelta(days=1) if direction < 0 else until + timedelta(days=1)
            if self.view.currentData() == "agenda" and direction < 0:
                target = since - timedelta(days=30)
        except (ManagerError, OverflowError) as error:
            self.feedback.setText(str(error))
            return
        self.anchor.setText(show_day(target.isoformat()))
        self.refresh()

    def _load(self, page: int) -> None:
        if page < 0:
            return
        code = self.code.text()
        try:
            if self.mode == "tasks":
                view = self.view.currentData()
                def operation():
                    return self.work.tasks(code, view, page), self.work.progress(code) if code.strip() else None
            elif self.mode == "results":
                state = self.view.currentData()
                operation = lambda: (self.work.results(code, state, page), None)
            elif self.mode == "calendar":
                anchor, view, source = input_date(self.anchor.text(), "Ngày tham chiếu"), self.view.currentData(), self.source.currentData()
                operation = lambda: (self.workspace.calendar.agenda(anchor, view, code, source), None)
            else:
                since, until = optional_day(self.since.text()), optional_day(self.until.text())
                operation = lambda: (self.work.timeline(code, since, until, page), None)
        except ManagerError as error:
            self.feedback.setText(str(error))
            return
        self.run(operation, lambda result: self._render(page, *result))

    def _render(self, page: int, rows: list[dict], progress: tuple[int, int] | None) -> None:
        self.page = page
        values = rows[page * PAGE_SIZE:] if self.mode == "calendar" else rows
        self.rows = values[:PAGE_SIZE]
        self.table.setRowCount(len(self.rows))
        if self.mode == "tasks":
            self.simple_list.clear()
            for lane in self.board:
                lane.clear()
        for index, row in enumerate(self.rows):
            if self.mode == "tasks":
                columns = (row["id"], row["case_code"], row["title"], PRIORITIES[row["priority"]],
                           show_day(row["due_on"]), TASK_STATES[row["status"]])
                label = f"#{row['id']} · {row['case_code']} · {row['title']}"
                for listing in (self.simple_list, self.board[list(TASK_STATES).index(row["status"])]):
                    item = QListWidgetItem(label)
                    item.setData(Qt.ItemDataRole.UserRole, index)
                    listing.addItem(item)
            elif self.mode == "results":
                state = RESULT_STATES[row["state"]]
                if row["state"] == "waiting" and row["follow_on"] and row["follow_on"] <= today().isoformat():
                    state = "Cần đôn đốc"
                columns = (row["case_code"], row["title"], show_day(row["required_on"]),
                           show_day(row["expected_on"]), show_day(row["follow_on"]), state)
            elif self.mode == "calendar":
                columns = (show_day(row["day"]), row["at"], row["title"], SOURCES[row["source"]], row["case_code"])
            else:
                columns = (row["case_code"], event_label(row["kind"]), show_day(row["occurred_on"]), row["recorded_at"], row["detail"])
            for column, value in enumerate(columns):
                self.table.setItem(index, column, QTableWidgetItem(str(value)))
        self.previous.setEnabled(page > 0)
        self.following.setEnabled(len(values) > PAGE_SIZE)
        message = f"Trang {page + 1} · {len(self.rows)} mục" if values else "Chưa có mục phù hợp."
        if progress is not None:
            message += f" · Công việc hoàn thành {progress[0]}/{progress[1]}"
        self.feedback.setText(message)
        if self.open_task is not None and self.mode == "tasks":
            task, self.open_task = self.open_task, None
            self.run(lambda: self.work.task_detail(task["id"]), lambda payload: self._task_details(task, *payload))

    def _select_lane(self, active) -> None:
        for lane in self.board:
            if lane is not active:
                lane.clearSelection()
                lane.setCurrentRow(-1)

    def _selected(self):
        index = self.table.currentRow()
        if self.mode == "tasks" and self.stack.currentIndex():
            lists = [self.simple_list] if self.stack.currentIndex() == 1 else self.board
            item = next((widget.currentItem() for widget in lists if widget.selectedItems()), None)
            index = item.data(Qt.ItemDataRole.UserRole) if item is not None else -1
        if 0 <= index < len(self.rows):
            return self.rows[index]
        self.feedback.setText("Hãy chọn một dòng.")
        return None

    def prompt(self, title: str, fields: tuple, parse: Callable = lambda *values: values, note: str = ""):
        dialog = EntryDialog(self, title, fields, parse, note, input_limit=3000)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        value = dialog.values
        dialog.deleteLater()
        return value if accepted else None

    def choice(self, title: str, body: str, actions: dict[str, str]) -> str | None:
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(655, 380)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(body)
        text.setReadOnly(True)
        layout.addWidget(text)
        buttons = QDialogButtonBox()
        buttons.addButton("Đóng", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(dialog.reject)
        chosen = []
        for key, label in actions.items():
            button = buttons.addButton(label, QDialogButtonBox.ButtonRole.ActionRole)
            def pick(_checked=False, action=key):
                chosen.append(action)
                dialog.accept()
            button.clicked.connect(pick)
        layout.addWidget(buttons)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()
        return chosen[0] if accepted and chosen else None

    def _confirm(self, title: str, message: str) -> bool:
        return QMessageBox.question(
            self, title, message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes

    def _inspect(self) -> None:
        row = self._selected()
        if row is None:
            return
        if self.mode == "tasks":
            self.run(lambda: self.work.task_detail(row["id"]), lambda payload: self._task_details(row, *payload))
        elif self.mode == "results":
            self.run(lambda: self.work.follow_history(row["id"]), lambda history: self._result_details(row, history))
        elif self.mode == "calendar":
            self._calendar_detail(row)
        else:
            self._timeline_detail(row)

    def _task_form(self, row: dict | None = None) -> None:
        item = row or {}
        task_id = item.get("id")
        fields = (
            ("Mã hồ sơ", item.get("case_code", self.code.text())),
            ("Tên công việc", item.get("title", "")), ("Nội dung", item.get("details", "")),
            ("Người thực hiện", item.get("owner", "")),
            ("Bắt đầu (tùy chọn)", show_day(item.get("starts_on"))), ("Hạn (tùy chọn)", show_day(item.get("due_on"))),
            ("Ưu tiên", {key: PRIORITIES[key] for key in dict.fromkeys((item.get("priority", 2), *PRIORITIES))}),
            ("Ghi chú", item.get("notes", "")),
        )
        if task_id is None:
            fields += (("Checklist (cách bằng dấu chấm phẩy)", ""),)
        def parse(code, title, details, owner, begins, due, priority, notes, checklist=""):
            return code, title, details, owner, optional_day(begins), optional_day(due), priority, notes, checklist_names(checklist)
        value = self.prompt("Sửa công việc" if row else "Thêm công việc", fields, parse, DATE_HINT)
        if value is not None:
            if row is not None and value[0] != row["case_code"]:
                self.feedback.setText("Mã hồ sơ của công việc đã tạo được giữ nguyên.")
                return
            self.run(lambda: self.work.save_task(*value, task_id=task_id, version=item.get("version", 0)), lambda _: self.refresh())

    def _task_details(self, row: dict, checklist: list[dict], dependencies: list[dict]) -> None:
        body = (f"#{row['id']} · {row['case_code']} · {row['title']}\n"
                f"{TASK_STATES[row['status']]} · {PRIORITIES[row['priority']]}\n"
                f"Phụ trách: {row['owner'] or '—'}\nBắt đầu: {show_day(row['starts_on']) or '—'}\n"
                f"Hạn: {show_day(row['due_on']) or '—'}\nHoàn thành: {show_day(row['completed_on']) or '—'}\n"
                f"Nội dung: {row['details'] or '—'}\nKết quả: {row['outcome'] or '—'}\nGhi chú: {row['notes'] or '—'}\n")
        body += "\nChecklist\n" + "\n".join(f"{'✓' if item['checked'] else '○'} {item['label']}" for item in checklist)
        body += "\n\nPhụ thuộc\n" + "\n".join(f"#{item['id']} {item['title']} · {TASK_STATES[item['status']]}" for item in dependencies)
        action = self.choice("Chi tiết công việc", body, {
            "edit": "Sửa…", "state": "Đổi trạng thái…", "check": "Checklist…", "deps": "Phụ thuộc…",
        })
        key, version = row["id"], row["version"]
        if action == "edit":
            self._task_form(row)
        elif action == "state":
            labels = {key: TASK_STATES[key] for key in dict.fromkeys((row["status"], *TASK_STATES))}
            value = self.prompt("Trạng thái công việc", (("Trạng thái", labels), ("Kết quả", row["outcome"])))
            if value is not None:
                self.run(lambda: self.work.task_status(key, version, *value), lambda _: self.refresh())
        elif action == "check":
            dialog = SelectionDialog(self, "Checklist", [(item["id"], item["label"], bool(item["checked"])) for item in checklist], add_items=True)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                selected = dialog.selected()
                additions = tuple(line.strip() for line in dialog.additions.toPlainText().splitlines() if line.strip())
                self.run(lambda: self.work.set_checklist(key, version, selected, additions), lambda _: self.refresh())
            dialog.deleteLater()
        elif action == "deps":
            value = self.prompt("Phụ thuộc công việc", (
                ("Mã việc", ", ".join(str(item["id"]) for item in dependencies)),
            ), lambda ids: selected_ids(ids), "Nhập mã việc trong cột Mã việc của cùng hồ sơ, phân cách bằng dấu phẩy.")
            if value is not None:
                self.run(lambda: self.work.set_dependencies(key, version, value), lambda _: self.refresh())

    def _templates(self) -> None:
        action = self.choice("Mẫu công việc", "Mẫu được lưu theo loại hồ sơ. Chọn mẫu để xem và áp dụng.", {
            "save": "Tạo hoặc cập nhật mẫu…", "apply": "Chọn mẫu để áp dụng…",
        })
        if action == "save":
            def form(items):
                choices = {item.id: item.name for item in items if item.enabled}
                if not choices:
                    self.feedback.setText("Hãy chọn loại hồ sơ đang dùng.")
                    return
                value = self.prompt("Lưu mẫu công việc", (
                    ("Loại hồ sơ", choices), ("Tên mẫu", ""), ("Checklist (cách bằng dấu chấm phẩy)", ""),
                ), lambda type_id, title, items: (type_id, title, checklist_names(items)))
                if value is not None:
                    self.run(lambda: self.work.save_template(*value), lambda _: self.refresh())
            self.run(self.workspace.cases.list_types, form)
        elif action == "apply":
            value = self.prompt("Chọn hồ sơ", (("Mã hồ sơ", self.code.text()),), lambda code: code)
            if value:
                self.run(lambda: self.work.templates(value), lambda templates: self._apply_templates(value, templates))

    def _apply_templates(self, code: str, rows: list[dict]) -> None:
        if not rows:
            self.feedback.setText("Loại hồ sơ này chưa có mẫu.")
            return
        items = [(row["id"], row["title"] + (" · " + ", ".join(json.loads(row["checklist"])) if json.loads(row["checklist"]) else ""), False) for row in rows]
        dialog = SelectionDialog(self, "Chọn các mẫu sẽ tạo", items)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            chosen = dialog.selected()
            if chosen:
                self.run(lambda: self.work.apply_templates(code, chosen), lambda _: self.refresh())
        dialog.deleteLater()

    def _result_form(self, row: dict | None = None) -> None:
        item = row or {}
        def parse(code, title, agency, doc, sent, required, expected, follow, deadline):
            return (code, title, agency, doc, input_date(sent, "Ngày gửi"), optional_day(required),
                    optional_day(expected), optional_day(follow), int(deadline) if deadline else None)
        values = self.prompt("Sửa yêu cầu" if row else "Thêm yêu cầu", (
            ("Mã hồ sơ", item.get("case_code", self.code.text())), ("Yêu cầu", item.get("title", "")),
            ("Đơn vị", item.get("agency", "")), ("Số văn bản", item.get("document_no", "")),
            ("Ngày gửi", show_day(item.get("sent_on", today().isoformat()))),
            ("Hạn bắt buộc (tùy chọn)", show_day(item.get("required_on"))),
            ("Ngày dự kiến (tùy chọn)", show_day(item.get("expected_on"))),
            ("Ngày đôn đốc (tùy chọn)", show_day(item.get("follow_on"))),
            ("Mã thời hạn cùng hồ sơ (tùy chọn)", str(item["deadline_id"]) if item.get("deadline_id") is not None else ""),
        ), parse, DATE_HINT)
        if values is not None:
            if row is not None and values[0] != row["case_code"]:
                self.feedback.setText("Mã hồ sơ của yêu cầu đã tạo được giữ nguyên.")
                return
            self.run(lambda: self.work.save_result(*values, result_id=item.get("id"), version=item.get("version", 0)),
                     lambda _: self.refresh())

    def _result_details(self, row: dict, history: list[dict]) -> None:
        body = (f"{row['case_code']} · {row['title']}\n{RESULT_STATES[row['state']]}\n"
                f"Đơn vị: {row['agency'] or '—'}\nVăn bản: {row['document_no'] or '—'}\n"
                f"Ngày gửi: {show_day(row['sent_on'])}\nHạn bắt buộc: {show_day(row['required_on']) or '—'}\n"
                f"Ngày dự kiến: {show_day(row['expected_on']) or '—'}\nNgày đôn đốc: {show_day(row['follow_on']) or '—'}\n"
                f"Thời hạn tham chiếu: {row['deadline_id'] or '—'}\nNgày nhận: {show_day(row['received_on']) or '—'}\n"
                f"Kết quả: {row['outcome'] or '—'}\n\nĐôn đốc · {row['follow_count']} lần\n")
        body += "\n".join(f"{show_day(item['occurred_on'])} · {item['note']}" for item in history)
        actions = {"edit": "Sửa…", "follow": "Ghi đôn đốc…", "close": "Nhận hoặc hủy…"} if row["state"] == "waiting" else {}
        action = self.choice("Chi tiết yêu cầu", body, actions)
        if action == "edit":
            self._result_form(row)
        elif action == "follow":
            value = self.prompt("Ghi lần đôn đốc", (
                ("Ngày đôn đốc", show_day(today().isoformat())), ("Nội dung", ""),
                ("Lần tiếp theo (tùy chọn)", ""),
            ), lambda day, note, upcoming: (input_date(day, "Ngày đôn đốc"), note, optional_day(upcoming)), DATE_HINT)
            if value is not None:
                self.run(lambda: self.work.follow_up(row["id"], row["version"], *value), lambda _: self.refresh())
        elif action == "close":
            value = self.prompt("Xử lý yêu cầu", (
                ("Thao tác", {"received": "Đã nhận kết quả", "cancelled": "Hủy theo dõi"}),
                ("Ngày", show_day(today().isoformat())), ("Nội dung hoặc lý do", ""),
            ), lambda state, day, note: (state, input_date(day, "Ngày xử lý"), note), DATE_HINT)
            if value is not None:
                self.run(lambda: self.work.close_result(row["id"], row["version"], *value), lambda _: self.refresh())

    def _calendar_form(self, row: dict | None = None) -> None:
        item = row or {}
        repeat = item.get("repeat", "none")
        values = self.prompt("Sửa cả chuỗi" if row else "Thêm sự kiện lịch", (
            ("Mã hồ sơ (tùy chọn)", item.get("case_code", self.code.text())),
            ("Tiêu đề", item.get("series_title", "")), ("Ngày bắt đầu", show_day(item.get("starts_on")) or self.anchor.text()),
            ("Giờ (UTC+07)", item.get("start_time", "09:00")),
            ("Lặp", {key: REPEATS[key] for key in dict.fromkeys((repeat, *REPEATS))}),
            ("Lặp đến ngày (tùy chọn)", show_day(item.get("until_on"))),
        ), lambda code, title, day, at, repeat, end: (code, title, input_date(day, "Ngày"), at, repeat, optional_day(end)), DATE_HINT)
        if values is not None:
            self.run(lambda: self.workspace.calendar.save_series(
                *values, event_id=item.get("id"), version=item.get("version", 0)
            ), lambda _: self.refresh())

    def _calendar_detail(self, row: dict) -> None:
        personal = row["source"] == "personal"
        actions = {}
        if personal:
            actions.update(series="Sửa cả chuỗi…", cancel_series="Hủy cả chuỗi…")
            if row["repeat"] != "none":
                actions.update(one="Sửa lần này…", cancel_one="Hủy lần này…")
        action = self.choice("Chi tiết lịch", f"{show_day(row['day'])} {row['at']}\n{row['title']}\n"
                             f"{SOURCES[row['source']]} · {row['case_code'] or 'Cá nhân'}", actions)
        if action == "series":
            self._calendar_form(row)
        elif action == "cancel_series" and self._confirm("Hủy lịch", "Hủy toàn bộ chuỗi đã chọn?"):
            self.run(lambda: self.workspace.calendar.cancel_series(row["id"], row["version"]), lambda _: self.refresh())
        elif action in ("one", "cancel_one"):
            original = date.fromisoformat(row["original_on"])
            if action == "cancel_one":
                if self._confirm("Hủy một lần", "Hủy lần xuất hiện đã chọn?"):
                    self.run(lambda: self.workspace.calendar.save_occurrence(
                        row["id"], row["version"], original, date.fromisoformat(row["day"]),
                        row["at"], row["title"], cancelled=True
                    ), lambda _: self.refresh())
            else:
                value = self.prompt("Sửa một lần xuất hiện", (
                    ("Ngày mới", show_day(row["day"])), ("Giờ (UTC+07)", row["at"]), ("Tiêu đề", row["title"]),
                ), lambda day, at, title: (input_date(day, "Ngày"), at, title), DATE_HINT)
                if value is not None:
                    self.run(lambda: self.workspace.calendar.save_occurrence(row["id"], row["version"], original, *value),
                             lambda _: self.refresh())

    def _manual_event(self) -> None:
        value = self.prompt("Ghi nhật ký nghiệp vụ", (
            ("Mã hồ sơ", self.code.text()), ("Loại", TIMELINE_KINDS),
            ("Ngày diễn ra", show_day(today().isoformat())), ("Nội dung", ""),
        ), lambda code, kind, day, detail: (code, kind, input_date(day, "Ngày diễn ra"), detail), DATE_HINT)
        if value is not None:
            self.run(lambda: self.work.manual_event(*value), lambda _: self.refresh())

    def _timeline_detail(self, row: dict) -> None:
        body = (f"{row['case_code']} · {event_label(row['kind'])}\nNgày diễn ra: {show_day(row['occurred_on'])}\n"
                f"Giờ ghi UTC: {row['recorded_at']}\nĐính chính mục: {row['corrects_id'] or '—'}\n\n{row['detail']}")
        actions = {"correct": "Đính chính…"} if row["kind"] in (*TIMELINE_KINDS, "correction") else {}
        if self.choice("Sự kiện nhật ký", body, actions) == "correct":
            value = self.prompt("Ghi đính chính", (("Ngày", show_day(today().isoformat())), ("Nội dung đính chính", "")),
                                lambda day, text: (input_date(day, "Ngày"), text), DATE_HINT)
            if value is not None:
                self.run(lambda: self.work.manual_event(row["case_code"], "correction", *value, row["id"]), lambda _: self.refresh())

    def _export(self) -> None:
        values = self.prompt("Xuất nhật ký", (
            ("Mã hồ sơ", self.code.text()), ("Từ ngày", self.since.text()), ("Đến ngày", self.until.text()),
        ), lambda code, since, until: (code, input_date(since, "Từ ngày"), input_date(until, "Đến ngày")),
            "Tệp CSV nằm trong thư mục exports của workspace và chứa nội dung nhật ký.")
        if values is not None:
            self.run(lambda: self.work.export_timeline(*values),
                     lambda path: self.feedback.setText(f"Đã lưu trong vault/exports · {path.name}"))
