from collections.abc import Callable
from datetime import datetime
from math import ceil

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .case_dialogs import plain_label
from .case_domain import STATUSES
from .dashboard import DashboardSnapshot, STATUS_ORDER
from .deadline_domain import WORKSPACE_TZ, show_time
from .desktop_style import COLORS, STATUS_COLORS, TONES


def action(text: str, on_click: Callable[[], None], role: str = "link") -> QPushButton:
    button = QPushButton(text)
    button.setProperty("role", role)
    button.clicked.connect(lambda: on_click())
    return button


class Metric(QPushButton):
    def __init__(self, title: str, tone: str, callback: Callable[[], None]) -> None:
        super().__init__()
        self.title = title
        self.tone = tone
        self.setProperty("role", "metric")
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.set_value(None)
        self.clicked.connect(lambda: callback())

    def set_value(self, value: int | None) -> None:
        self.display_value = "—" if value is None else str(value)
        self.setAccessibleName(f"{self.title} · {self.display_value}")
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(146, 92)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(COLORS["stripe"] if self.underMouse() or self.isDown() else COLORS["surface"]))
        painter.setPen(QPen(QColor(COLORS["accent"] if self.hasFocus() else COLORS["border"]), 2 if self.hasFocus() else 1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 9, 9)
        painter.setPen(QColor(COLORS["muted"]))
        painter.drawText(QRectF(15, 10, self.width() - 30, 21),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.title)
        font = QFont(self.font())
        font.setPixelSize(34)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(TONES[self.tone][1] if self.tone else COLORS["text"]))
        painter.drawText(QRectF(15, 32, self.width() - 30, 45),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.display_value)
        painter.end()


class StatusRing(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.counts: dict[str, int] = {}
        self.loaded = False
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(104, 104)

    def set_counts(self, counts: dict[str, int]) -> None:
        self.counts, self.loaded = counts, True
        self.setAccessibleName(f"Tổng số hồ sơ đang quản lý · {sum(counts.values())}")
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        inner = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        painter.setPen(QPen(QColor(COLORS["border"]), 11))
        painter.drawEllipse(inner)
        units = 360 * 16
        total = sum(self.counts.values())
        start = 90 * 16
        cumulative = used = 0
        if total:
            for state in STATUS_ORDER:
                cumulative += self.counts.get(state, 0)
                end = round(units * cumulative / total)
                span, used = end - used, end
                if span > 0:
                    painter.setPen(QPen(QColor(STATUS_COLORS[state]), 11))
                    painter.drawArc(inner, start, -span)
                    start -= span
        font = QFont(self.font())
        font.setPixelSize(21)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(COLORS["text"]))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(total) if self.loaded else "—")
        painter.end()


def card(title: str, link: str | None = None, callback: Callable[[], None] | None = None):
    frame = QFrame()
    frame.setProperty("role", "card")
    frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(7)
    header = QHBoxLayout()
    label = plain_label(title)
    label.setObjectName("sectionTitle")
    header.addWidget(label, 1)
    if link is not None and callback is not None:
        header.addWidget(action(link, callback))
    layout.addLayout(header)
    return frame, layout


def remaining(end: int, now: int) -> tuple[str, str, str]:
    seconds = end - now
    if seconds < 0:
        age = -seconds
        suffix = f"{age // 86400} ngày" if age >= 86400 else f"{max(1, ceil(age / 3600))} giờ" if age >= 3600 else f"{max(1, ceil(age / 60))} phút"
        return f"Quá {suffix}", *TONES["danger"]
    if seconds == 0:
        return "Đến hạn", *TONES["danger"]
    if seconds <= 86400:
        suffix = f"{ceil(seconds / 3600)} giờ" if seconds >= 3600 else f"{ceil(seconds / 60)} phút"
        return suffix, *TONES["priority"]
    count = ceil(seconds / 86400)
    return f"{count} ngày", *TONES["warning"]


class DashboardView(QWidget):
    def __init__(
        self, open_cases: Callable[[str | None], None], open_deadlines: Callable[[str], None],
        open_deadline: Callable[[int, str], None], open_tasks: Callable[[], None],
        open_task: Callable[[dict], None], open_results: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setObjectName("dashboard")
        self.open_deadline, self.open_task = open_deadline, open_task
        self.records: list[dict] = []
        self.columns = None
        self.date_label = plain_label("")
        self.date_label.setObjectName("muted")
        self.warning = plain_label("")
        self.warning.setObjectName("clockWarning")
        self.warning.hide()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("dashScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("dashboardScrollBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 12)
        layout.setSpacing(13)
        layout.addWidget(self.date_label)
        layout.addWidget(self.warning)
        self.metrics = [
            Metric("Đang giải quyết", "", lambda: open_cases("active")),
            Metric("Sắp hết hạn", "warning", lambda: open_deadlines("upcoming")),
            Metric("Quá hạn", "danger", lambda: open_deadlines("overdue")),
            Metric("Việc hôm nay", "info", open_tasks),
        ]
        self.metric_grid = QGridLayout()
        self.metric_grid.setSpacing(12)
        layout.addLayout(self.metric_grid)

        priority, priority_layout = card("Thời hạn cần ưu tiên", "Xem danh sách", lambda: open_deadlines("priority"))
        self.priority_empty = plain_label("Đang tải thời hạn…")
        self.priority_empty.setObjectName("muted")
        priority_layout.addWidget(self.priority_empty)
        self.table = QTableWidget(0, 4)
        self.table.setObjectName("priorityTable")
        self.table.setHorizontalHeaderLabels(("Mã hồ sơ", "Thời hạn", "Mốc kết thúc", "Còn lại"))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.cellActivated.connect(lambda row, _: self._open_record(row))
        self.table.hide()
        priority_layout.addWidget(self.table)
        layout.addWidget(priority)

        tasks, tasks_layout = card("Công việc hôm nay", "Xem danh sách", open_tasks)
        self.task_rows = QVBoxLayout()
        self.task_rows.setSpacing(3)
        tasks_layout.addLayout(self.task_rows)
        tasks_layout.addStretch()

        states, states_layout = card("Tình trạng hồ sơ", "Tất cả hồ sơ", lambda: open_cases(None))
        state_body = QHBoxLayout()
        self.ring = StatusRing()
        state_body.addWidget(self.ring, alignment=Qt.AlignmentFlag.AlignVCenter)
        legend = QVBoxLayout()
        legend.setSpacing(2)
        self.status_values = {}
        for state in STATUS_ORDER:
            line = QHBoxLayout()
            dot = QLabel("")
            dot.setFixedSize(8, 8)
            dot.setStyleSheet(f"background: {STATUS_COLORS[state]}; border-radius: 4px;")
            line.addWidget(dot)
            line.addWidget(action(STATUSES[state], lambda key=state: open_cases(key)), 1)
            value = QLabel("—")
            value.setMinimumWidth(20)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.status_values[state] = value
            line.addWidget(value)
            legend.addLayout(line)
        state_body.addLayout(legend, 1)
        states_layout.addLayout(state_body)
        states_layout.addStretch()

        self.lower_cards = (tasks, states)
        self.lower_grid = QGridLayout()
        self.lower_grid.setSpacing(12)
        layout.addLayout(self.lower_grid)

        footer = QHBoxLayout()
        self.follow = action("Theo dõi kết quả", open_results)
        footer.addWidget(self.follow)
        footer.addStretch()
        self.pending_label = plain_label("")
        self.pending_label.setObjectName("statusNote")
        footer.addWidget(self.pending_label)
        layout.addLayout(footer)
        layout.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll)
        self._set_columns(4)
        self._render_tasks(None)

    def resizeEvent(self, event) -> None:
        self._set_columns(4 if event.size().width() >= 700 else 2)
        super().resizeEvent(event)

    def _set_columns(self, columns: int) -> None:
        if columns == self.columns:
            return
        self.columns = columns
        for index, widget in enumerate(self.metrics):
            self.metric_grid.removeWidget(widget)
            self.metric_grid.addWidget(widget, index // columns, index % columns)
        for index, widget in enumerate(self.lower_cards):
            self.lower_grid.removeWidget(widget)
            self.lower_grid.addWidget(widget, 0 if columns == 4 else index, index if columns == 4 else 0)
        for index in range(4):
            self.metric_grid.setColumnStretch(index, int(index < columns))
        for index in range(2):
            self.lower_grid.setColumnStretch(index, int(columns == 4 or index == 0))

    def set_error(self) -> None:
        self.warning.setText("Chưa tải được số liệu. Mở lại Tổng quan để thử lại.")
        self.warning.show()

    def update_data(self, data: DashboardSnapshot) -> None:
        self.date_label.setText(datetime.fromtimestamp(data.now, WORKSPACE_TZ).strftime("%d/%m/%Y · UTC+07"))
        self.warning.setText("Giờ Windows đã thay đổi. Hãy đối chiếu trong Thông báo thời hạn.")
        self.warning.setVisible(not data.clock_ready)
        values = (data.cases.get("active", 0), data.upcoming if data.clock_ready else None,
                  data.overdue if data.clock_ready else None, data.tasks_today)
        for metric, value in zip(self.metrics, values, strict=True):
            metric.set_value(value)
        self._render_deadlines(data.deadlines if data.clock_ready else [], data.now, data.clock_ready)
        self._render_tasks(data.today_tasks)
        self.ring.set_counts(data.cases)
        for state, value in self.status_values.items():
            value.setText(str(data.cases.get(state, 0)))
        self.follow.setText(f"{data.follow_count} yêu cầu cần đôn đốc")
        self.pending_label.setText(f"{data.pending} mốc chờ xác nhận")

    def _open_record(self, index: int) -> None:
        if 0 <= index < len(self.records):
            row = self.records[index]
            self.open_deadline(row["id"], row["case_code"])

    def _render_deadlines(self, records: list[dict], now: int, ready: bool) -> None:
        self.records = records
        self.table.setRowCount(len(records))
        for index, row in enumerate(records):
            countdown, background, foreground = remaining(row["effective_end"], now)
            for column, text in enumerate((row["case_code"], row["title"], show_time(row["effective_end"]), countdown)):
                value = QTableWidgetItem(text)
                value.setToolTip(text)
                if column == 3:
                    value.setBackground(QColor(background))
                    value.setForeground(QColor(foreground))
                    value.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(index, column, value)
        self.table.setFixedHeight(self.table.horizontalHeader().sizeHint().height() + len(records) * 32 + 3)
        self.table.setVisible(bool(records))
        self.priority_empty.setText("Chưa có thời hạn quá hạn hoặc đến trong 7 ngày." if ready else "Chờ xác nhận giờ Windows.")
        self.priority_empty.setVisible(not records)

    def _render_tasks(self, tasks: list[dict] | None) -> None:
        while self.task_rows.count():
            item = self.task_rows.takeAt(0)
            item.widget().hide()
            item.widget().deleteLater()
        if not tasks:
            label = plain_label("Đang tải công việc…" if tasks is None else "Chưa có công việc đến hạn hôm nay.")
            label.setObjectName("muted")
            self.task_rows.addWidget(label)
            return
        for row in tasks:
            title = f"{row['title']} · {row['case_code']}"
            button = action(title, lambda item=row: self.open_task(item), "workRow")
            button.setToolTip(title)
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.task_rows.addWidget(button)
