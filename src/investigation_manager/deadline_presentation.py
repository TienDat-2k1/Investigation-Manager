from typing import Callable

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .case_dialogs import form_buttons, input_date, plain_label
from .deadline_domain import CATEGORIES, STATES, UNITS, now_stamp, offset_label, parse_time, show_time, urgency
from .deadline_service import ENTRY_LIMIT
from .desktop_style import DEADLINE_TONES, TONES
from .errors import ManagerError
from .workspace import Workspace


class EntryDialog(QDialog):
    def __init__(self, parent: QWidget, title: str, fields: tuple, parse: Callable, note: str = "", *,
                 input_limit: int = 1000) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        self.resize(570, 0)
        self.values = None
        self.parse = parse
        self.inputs = []
        layout = QVBoxLayout(self)
        if note:
            layout.addWidget(plain_label(note))
        form = QFormLayout()
        for label, initial in fields:
            if isinstance(initial, dict):
                field = QComboBox()
                for key, display in initial.items():
                    field.addItem(display, key)
            else:
                field = QLineEdit(initial)
                field.setMaxLength(input_limit)
            self.inputs.append(field)
            form.addRow(label, field)
        layout.addLayout(form)
        self.error = form_buttons(layout, "Tiếp tục", self)

    def accept(self) -> None:
        try:
            self.values = self.parse(*(
                field.currentData() if isinstance(field, QComboBox) else field.text().strip()
                for field in self.inputs
            ))
        except ManagerError as error:
            self.error.setText(str(error))
        except ValueError:
            self.error.setText("Hãy kiểm tra định dạng các giá trị đã nhập.")
        else:
            super().accept()


class DeadlinePage(QWidget):
    def __init__(self, workspace: Workspace, submit: Callable, *, mode: str = "deadlines",
                 code: str = "", window: str = "all", open_id: int | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.workspace = workspace
        self.submit = submit
        self.mode = mode
        self.page = 0
        self.working = False
        self.rows: list[dict] = []
        self.open_id = open_id
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        options = QHBoxLayout()
        if mode == "deadlines":
            self.filter_code = QLineEdit(code)
            self.filter_code.setPlaceholderText("Lọc theo mã hồ sơ")
            self.filter_code.setMaxLength(60)
            self.filter_code.returnPressed.connect(self.refresh)
            options.addWidget(self.filter_code, 1)
            self.filter_state = QComboBox()
            for key, value in {"open": "Đang theo dõi", "all": "Tất cả", **{k:v for k,v in STATES.items() if k != "open"}}.items():
                self.filter_state.addItem(value, key)
            self.filter_state.currentIndexChanged.connect(self.refresh)
            options.addWidget(self.filter_state)
            self.filter_window = QComboBox()
            self.filter_window.setAccessibleName("Khoảng thời hạn")
            for key, label in (("all", "Mọi thời điểm"), ("priority", "Ưu tiên"),
                               ("upcoming", "Trong 7 ngày tới"), ("overdue", "Quá hạn")):
                self.filter_window.addItem(label, key)
            self.filter_window.setCurrentIndex(self.filter_window.findData(window))
            self.filter_window.currentIndexChanged.connect(self.refresh)
            options.addWidget(self.filter_window)
            self.button(options, "Lọc", self.refresh)
            self.button(options, "Thêm đề xuất…", self._create)
            headers = ("Hồ sơ", "Thời hạn", "Nhóm", "Mốc hiệu lực", "Mốc đề xuất", "Tình trạng")
        elif mode == "rules":
            options.addWidget(plain_label("Chỉ dùng quy tắc có căn cứ và đã được kiểm chứng."), 1)
            self.button(options, "Thêm phiên bản…", self._create_rule)
            headers = ("Mã / phiên bản", "Quy tắc", "Loại hồ sơ", "Sự kiện", "Hiệu lực từ", "Tình trạng")
        else:
            self.show_history = QCheckBox("Hiện lịch sử và mục đang hoãn")
            self.show_history.toggled.connect(self.refresh)
            options.addWidget(self.show_history)
            options.addStretch()
            self.button(options, "Ngưỡng nhắc…", self._offsets)
            self.button(options, "Quét lại", self.refresh)
            self.button(options, "Xác nhận giờ Windows…", self._clock_review)
            headers = ("Hồ sơ", "Thời hạn", "Ngưỡng", "Phát sinh", "Tình trạng")
        layout.addLayout(options)
        self.feedback = plain_label("")
        layout.addWidget(self.feedback)
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.cellDoubleClicked.connect(lambda *_: self._inspect())
        layout.addWidget(self.table, 1)
        footer = QHBoxLayout()
        if mode == "alerts":
            self.button(footer, "Mở thời hạn", self._inspect)
            self.button(footer, "Đã đọc", lambda: self._mark("read"))
            self.button(footer, "Hoãn…", lambda: self._mark("snooze"))
            self.button(footer, "Đã xử lý", lambda: self._mark("resolve"))
        else:
            self.button(footer, "Mở chi tiết", self._inspect)
        footer.addStretch()
        self.previous = self.button(footer, "Trang trước", lambda: self._load(self.page - 1))
        self.following = self.button(footer, "Trang sau", lambda: self._load(self.page + 1))
        self.previous.setEnabled(False)
        self.following.setEnabled(False)
        layout.addLayout(footer)

    @staticmethod
    def button(layout, label: str, callback: Callable) -> QPushButton:
        button = QPushButton(label)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    @property
    def service(self):
        return self.workspace.deadlines

    def run(self, operation: Callable, callback: Callable) -> None:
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
                callback(result)

        self.submit(operation, done)

    def refresh(self) -> None:
        self._load(0)

    def _load(self, page: int) -> None:
        if self.mode == "deadlines":
            code, state = self.filter_code.text(), self.filter_state.currentData()
            window = self.filter_window.currentData()
            operation = lambda: (self.service.list_deadlines(code, page, state, window=window), True)
        elif self.mode == "rules":
            operation = lambda: (self.service.rules(page), True)
        else:
            history = self.show_history.isChecked()

            def operation():
                ready = self.service.scan()
                return self.service.alerts(page, history), ready

        self.run(operation, lambda result: self._render(page, *result))

    def _render(self, page: int, rows: list[dict], ready: bool) -> None:
        self.page = page
        self.rows = rows[:ENTRY_LIMIT]
        self.table.setRowCount(len(self.rows))
        now = now_stamp()
        for index, row in enumerate(self.rows):
            if self.mode == "deadlines":
                status = urgency(row["effective_end"], now, row["state"])
                if row["state"] == "open" and row["effective_end"] is None and row["pending_id"] is None:
                    status = "Cần lập đề xuất"
                values = (row["case_code"], row["title"], CATEGORIES[row["category"]], show_time(row["effective_end"]),
                          show_time(row["proposed_end"]), status)
            elif self.mode == "rules":
                values = (f"{row['code']} / {row['version']}", row["name"], row["type_name"], row["trigger_name"],
                          row["effective_from"], RULE_STATES[row["state"]])
            else:
                status = ("Đã thay thế" if row["superseded_at"] is not None else
                          "Đã xử lý" if row["resolved_at"] is not None else
                          "Đang hoãn" if (row["snoozed_until"] or 0) > now else
                          "Đã đọc" if row["read_at"] is not None else "Chưa đọc")
                values = (row["case_code"], row["title"], offset_label(row["offset_minutes"]),
                          show_time(row["occurrence_at"]), status)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                tone = DEADLINE_TONES.get(value) if self.mode == "deadlines" and column == 5 else None
                if tone is not None:
                    background, foreground = TONES[tone]
                    item.setBackground(QColor(background))
                    item.setForeground(QColor(foreground))
                self.table.setItem(index, column, item)
        self.previous.setEnabled(page > 0)
        self.following.setEnabled(len(rows) > ENTRY_LIMIT)
        self.feedback.setText(
            "Giờ Windows đã thay đổi. Hãy đối chiếu rồi chọn Xác nhận giờ Windows để quét tiếp."
            if not ready else f"Trang {page + 1} · {len(self.rows)} mục" if rows else "Chưa có mục phù hợp."
        )
        if self.open_id is not None:
            key, self.open_id = self.open_id, None
            self.run(lambda: self.service.deadline(key), self._deadline_detail)

    def _selected(self):
        index = self.table.currentRow()
        if 0 <= index < len(self.rows):
            return self.rows[index]
        self.feedback.setText("Hãy chọn một dòng.")
        return None

    def _prompt(self, title: str, fields: tuple, parse: Callable, note: str = ""):
        dialog = EntryDialog(self, title, fields, parse, note)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        values = dialog.values
        dialog.deleteLater()
        return values if accepted else None

    def _create(self) -> None:
        def parse(code, title, category, basis, end, start, trigger):
            return code, title, category, basis, parse_time(end) if end else None, parse_time(start) if start else None, trigger

        values = self._prompt("Đề xuất thời hạn", (
            ("Mã hồ sơ", self.filter_code.text()), ("Tên thời hạn", ""), ("Nhóm", CATEGORIES), ("Căn cứ", ""),
            ("Kết thúc (UTC+07)", ""), ("Bắt đầu (UTC+07)", ""), ("Sự kiện bắt đầu", ""),
        ), parse, "Nhập dd/mm/yyyy HH:mm. Để tính bằng quy tắc, bỏ trống mốc kết thúc và nhập mốc cùng sự kiện bắt đầu.")
        if values is not None:
            def saved(_):
                self.filter_code.setText(values[0])
                self.refresh()
            self.run(lambda: self.service.create(*values), saved)

    def _inspect(self) -> None:
        row = self._selected()
        if row is None:
            return
        if self.mode == "rules":
            self._rule_detail(row)
        elif self.mode == "deadlines":
            self._deadline_detail(row)
        else:
            self.run(lambda: self.service.deadline(row["deadline_id"]), self._deadline_detail)

    def _detail_choice(self, title: str, body: str, actions: dict[str, str]) -> str | None:
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(610, 390)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(body)
        text.setReadOnly(True)
        layout.addWidget(text)
        buttons = QDialogButtonBox()
        picked = []
        for action, label in actions.items():
            button = buttons.addButton(label, QDialogButtonBox.ButtonRole.ActionRole)
            def choose(_checked=False, value=action):
                picked.append(value)
                dialog.accept()
            button.clicked.connect(choose)
        buttons.addButton("Đóng", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()
        return picked[0] if accepted and picked else None

    def _deadline_detail(self, row: dict) -> None:
        actions = {"history": "Lịch sử"}
        if row["state"] == "open":
            if row["pending_id"] is not None:
                actions.update(confirm="Xác nhận mốc", discard="Bỏ đề xuất")
            elif row["current_version"] is not None:
                actions.update(revise="Đổi mốc…")
            else:
                actions.update(revise="Lập lại mốc…")
            actions["finish"] = "Đóng thời hạn…"
        body = (f"{row['case_code']} · {row['title']}\nMã thời hạn: {row['id']}\nNhóm: {CATEGORIES[row['category']]}\n"
                f"Mốc hiệu lực: {show_time(row['effective_end'])}\n"
                f"Căn cứ mốc hiệu lực: {row['effective_basis'] or '—'}\nMốc đề xuất: {show_time(row['proposed_end'])}\n"
                f"Bắt đầu đề xuất: {show_time(row['proposed_start'])}\nCăn cứ đề xuất: {row['proposed_basis'] or '—'}")
        if row["applied_rule_state"] == "revoked":
            body += "\nQuy tắc của mốc hiệu lực đã thu hồi. Hãy rà soát lại mốc."
        if row["proposed_rule"] is not None:
            body += f"\nQuy tắc {row['rule_code']} / {row['rule_version']}\nNguồn: {row['rule_source']}"
        action = self._detail_choice("Chi tiết thời hạn (UTC+07)", body, actions)
        if action in ("confirm", "discard"):
            self.run(lambda: self.service.decide(row["id"], row["pending_id"], action == "confirm"), lambda _: self.refresh())
        elif action == "history":
            self._history(row["id"], 0)
        elif action == "revise":
            choices = ({"initial": "Lập lại mốc"} if row["current_version"] is None
                       else {"extension": "Gia hạn", "adjustment": "Điều chỉnh"})
            values = self._prompt("Đề xuất thay đổi", (
                ("Thao tác", choices),
                ("Kết thúc mới (UTC+07)", show_time(row["effective_end"]) if row["effective_end"] is not None else ""),
                ("Căn cứ", ""),
            ), lambda kind, end, basis: (kind, parse_time(end), basis))
            if values is not None:
                self.run(lambda: self.service.revise(row["id"], row["current_version"], *values), lambda _: self.refresh())
        elif action == "finish":
            choices = {"cancelled": "Hủy thời hạn"}
            if row["current_version"] is not None:
                choices["completed"] = "Hoàn thành"
            values = self._prompt("Đóng thời hạn", (("Thao tác", choices), ("Lý do", "")), lambda *items: items)
            if values is not None:
                self.run(lambda: self.service.finish(row["id"], row["current_version"], *values), lambda _: self.refresh())

    def _history(self, deadline_id: int, page: int) -> None:
        def display(rows):
            labels = {
                "proposed": "Lập đề xuất", "discarded": "Bỏ đề xuất", "confirmed_initial": "Xác nhận mốc",
                "confirmed_extension": "Xác nhận gia hạn", "confirmed_adjustment": "Xác nhận điều chỉnh",
                "completed": "Hoàn thành", "cancelled": "Hủy thời hạn",
            }
            body = "\n\n".join(f"{show_time(row['occurred_at'])} · {labels[row['action']]}\n{row['detail']}"
                               for row in rows[:ENTRY_LIMIT])
            actions = {}
            if page:
                actions["prev"] = "Trang trước"
            if len(rows) > ENTRY_LIMIT:
                actions["next"] = "Trang sau"
            choice = self._detail_choice("Lịch sử thời hạn (UTC+07)", body, actions)
            if choice:
                self._history(deadline_id, page + (1 if choice == "next" else -1))
        self.run(lambda: self.service.history(deadline_id, page), display)

    def _create_rule(self) -> None:
        self.run(lambda: self.workspace.cases.list_types(), self._rule_form)

    def _rule_form(self, items) -> None:
        types = {item.id: item.name for item in items if item.enabled}
        if not types:
            self.feedback.setText("Hãy bật ít nhất một loại hồ sơ.")
            return
        def parse(code, name, type_id, trigger, category, unit, amount, policy, source, since, until):
            return (code, name, type_id, trigger, category, unit, int(amount), policy, source,
                    input_date(since, "Hiệu lực từ"), input_date(until, "Hết hiệu lực") if until else None)
        values = self._prompt("Phiên bản quy tắc mới", (
            ("Mã quy tắc", ""), ("Tên", ""), ("Loại hồ sơ", types), ("Sự kiện bắt đầu", ""),
            ("Nhóm", CATEGORIES), ("Đơn vị", UNITS), ("Số lượng", ""),
            ("Ngày cuối không tồn tại", {"strict": "Yêu cầu nhập thủ công", "clamp": "Dùng ngày cuối tháng"}),
            ("Văn bản và điều khoản", ""), ("Hiệu lực từ", ""), ("Hết hiệu lực (có thể trống)", ""),
        ), parse, "Ngày theo dd/mm/yyyy. Lưu phiên bản ở trạng thái bản nháp.")
        if values is not None:
            self.run(lambda: self.service.save_rule(*values), lambda _: self.refresh())

    def _rule_detail(self, row: dict) -> None:
        actions = {"verify": "Ghi nhận kiểm chứng…"} if row["state"] == "draft" else (
            {"revoke": "Thu hồi…"} if row["state"] == "verified" else {}
        )
        body = (f"{row['code']} / {row['version']} · {row['name']}\n"
                f"{row['type_name']} · {CATEGORIES[row['category']]}\nSự kiện: {row['trigger_name']}\n"
                f"Lượng: {row['amount']} {UNITS[row['unit']]}\n"
                f"Ngày cuối: {'Ngày cuối tháng' if row['policy'] == 'clamp' else 'Yêu cầu nhập thủ công'}\n"
                f"Hiệu lực: {row['effective_from']} đến {row['effective_to'] or '—'}\n"
                f"Nguồn: {row['source']}\nKiểm chứng: {row['verification'] or '—'}")
        action = self._detail_choice("Chi tiết quy tắc", body, actions)
        if action:
            values = self._prompt("Kiểm chứng quy tắc" if action == "verify" else "Thu hồi quy tắc",
                                  (("Người có trách nhiệm và căn cứ", ""),), lambda value: value)
            if values is not None:
                self.run(lambda: self.service.change_rule(row["id"], action == "verify", values), lambda _: self.refresh())

    def _offsets(self) -> None:
        def show(values):
            entered = self._prompt("Cấu hình ngưỡng nhắc",
                                   (("Ngưỡng trước hạn (phút)", ", ".join(map(str, values))),),
                                   lambda text: tuple(int(value.strip()) for value in text.split(",") if value.strip()),
                                   "Tách các mức bằng dấu phẩy. Ví dụ 1440 là 1 ngày, 60 là 1 giờ.")
            if entered is not None:
                self.run(lambda: self.service.configure_alerts(entered), lambda _: self.refresh())
        self.run(self.service.offsets, show)

    def _mark(self, action: str) -> None:
        row = self._selected()
        if row is None:
            return
        minutes = 60
        if action == "snooze":
            minutes, accepted = QInputDialog.getInt(self, "Hoãn thông báo", "Hoãn bao nhiêu phút", 60, 1, 525600)
            if not accepted:
                return
        self.run(lambda: self.service.mark_alert(row["id"], action, minutes), lambda _: self.refresh())

    def _clock_review(self) -> None:
        confirmed = QMessageBox.question(
            self, "Xác nhận giờ Windows", "Bạn đã đối chiếu giờ Windows và muốn tiếp tục quét cảnh báo?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        )
        if confirmed == QMessageBox.StandardButton.Yes:
            self.run(lambda: self.service.scan(acknowledge=True), lambda _: self.refresh())


RULE_STATES = {"draft": "Bản nháp", "verified": "Đã kiểm chứng", "revoked": "Đã thu hồi"}
