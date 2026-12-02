from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .desktop_style import COLORS

NAVIGATION = (
    ("dashboard", "Tổng quan"),
    ("cases", "Quản lý hồ sơ"),
    ("deadlines", "Thời hạn tố tụng"),
    ("tasks", "Công việc"),
    ("calendar", "Lịch công tác"),
    ("results", "Theo dõi kết quả"),
    ("timeline", "Nhật ký hoạt động"),
    ("alerts", "Thông báo thời hạn"),
    ("security", "Sao lưu và bảo mật"),
)

ICONS = {
    "brand": (((10, 2), (17, 5), (17, 13), (10, 18), (3, 13), (3, 5), (10, 2)),),
    "dashboard": (((3, 3), (17, 3), (17, 17), (3, 17), (3, 3)), ((10, 3), (10, 17)), ((3, 10), (17, 10))),
    "cases": (((2, 5), (8, 5), (10, 7), (18, 7), (18, 16), (2, 16), (2, 5)),),
    "tasks": (((4, 4), (16, 4), (16, 17), (4, 17), (4, 4)), ((7, 10), (9, 12), (13, 8))),
    "calendar": (((3, 5), (17, 5), (17, 17), (3, 17), (3, 5)), ((3, 9), (17, 9)), ((7, 3), (7, 7)), ((13, 3), (13, 7))),
    "results": (((3, 4), (17, 4), (17, 16), (3, 16), (3, 4)), ((3, 5), (10, 10), (17, 5))),
    "timeline": (((5, 4), (5, 16)), ((5, 5), (16, 5)), ((5, 10), (14, 10)), ((5, 15), (16, 15))),
    "security": (((10, 2), (17, 5), (17, 13), (10, 18), (3, 13), (3, 5), (10, 2)),
                 ((6, 10), (9, 13), (14, 7))),
    "lock": (((5, 9), (15, 9), (15, 17), (5, 17), (5, 9)), ((7, 9), (7, 5), (10, 3), (13, 5), (13, 9))),
    "alerts": (((4, 14), (6, 11), (6, 6), (10, 3), (14, 6), (14, 11), (16, 14), (4, 14)), ((8, 17), (12, 17))),
}


def line_icon(name: str, color: str = COLORS["nav_muted"], coordinate_size: int = 20) -> QIcon:
    pixmap = QPixmap(coordinate_size * 2, coordinate_size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(2)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(coordinate_size / 20, coordinate_size / 20)
    pen = QPen(QColor(color))
    pen.setWidthF(1.55)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    if name == "deadlines":
        painter.drawEllipse(QRectF(3, 3, 14, 14))
        painter.drawLine(QPointF(10, 6), QPointF(10, 10))
        painter.drawLine(QPointF(10, 10), QPointF(13, 12))
    else:
        for segment in ICONS[name]:
            painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in segment]))
    painter.end()
    return QIcon(pixmap)


class WorkspaceShell(QWidget):
    def __init__(
        self, navigate: Callable[[str], None], search: Callable[[str], None],
        create: Callable[[], None], lock: Callable[[], None],
    ) -> None:
        super().__init__()
        self.setObjectName("workspaceShell")
        self.compact: bool | None = None
        self.content: QWidget | None = None
        self.buttons: dict[str, QPushButton] = {}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 12)
        sidebar_layout.setSpacing(12)
        brand_row = QHBoxLayout()
        brand = QLabel()
        brand.setObjectName("brandMark")
        brand.setFixedSize(39, 39)
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setPixmap(line_icon("brand", COLORS["surface"], 23).pixmap(QSize(23, 23)))
        brand.setAccessibleName("Investigation Manager")
        brand_row.addWidget(brand)
        self.brand_text = QWidget()
        brand_names = QVBoxLayout(self.brand_text)
        brand_names.setContentsMargins(0, 0, 0, 0)
        brand_names.setSpacing(2)
        name, detail = QLabel("INVESTIGATION"), QLabel("MANAGER")
        name.setObjectName("brandName")
        detail.setObjectName("brandDetail")
        brand_names.addWidget(name)
        brand_names.addWidget(detail)
        brand_row.addWidget(self.brand_text, 1)
        sidebar_layout.addLayout(brand_row)

        scroll = QScrollArea()
        scroll.setObjectName("sidebarScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = self.sidebar_body = QWidget()
        body.setObjectName("sidebarBody")
        links = QVBoxLayout(body)
        links.setContentsMargins(0, 0, 0, 0)
        links.setSpacing(4)
        self.groups = []
        group = QButtonGroup(self)
        group.setExclusive(True)
        for route, label in NAVIGATION:
            if route in ("dashboard", "alerts"):
                section = QLabel("QUẢN LÝ NGHIỆP VỤ" if route == "dashboard" else "KHÔNG GIAN LÀM VIỆC")
                section.setObjectName("navGroup")
                section.setContentsMargins(9, 6, 0, 4)
                self.groups.append(section)
                links.addWidget(section)
            button = QPushButton(label)
            button.setProperty("role", "nav")
            button.setCheckable(True)
            button.setAutoExclusive(False)
            button.setToolTip(label)
            button.setAccessibleName(label)
            button.setIcon(line_icon(route))
            button.setIconSize(QSize(20, 20))
            button.setMinimumHeight(37)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda checked=False, key=route: navigate(key))
            self.buttons[route] = button
            group.addButton(button)
            links.addWidget(button)
        links.addStretch()
        scroll.setWidget(body)
        sidebar_layout.addWidget(scroll, 1)

        self.lock_button = QPushButton("Khóa ứng dụng")
        self.lock_button.setProperty("role", "nav")
        self.lock_button.setAccessibleName("Khóa ứng dụng")
        self.lock_button.setToolTip("Khóa ứng dụng")
        self.lock_button.setIcon(line_icon("lock"))
        self.lock_button.setIconSize(QSize(20, 20))
        self.lock_button.clicked.connect(lock)
        sidebar_layout.addWidget(self.lock_button)
        layout.addWidget(self.sidebar)

        main_column = QVBoxLayout()
        main_column.setContentsMargins(0, 0, 0, 0)
        main_column.setSpacing(0)
        top = QFrame()
        top.setObjectName("topbar")
        bar = QHBoxLayout(top)
        bar.setContentsMargins(21, 10, 21, 10)
        bar.setSpacing(12)
        self.workspace_text = QLabel("Không gian làm việc")
        self.workspace_text.setObjectName("workspaceLabel")
        bar.addWidget(self.workspace_text)
        bar.addStretch()
        self.search = QLineEdit()
        self.search.setObjectName("quickSearch")
        self.search.setAccessibleName("Tìm hồ sơ theo mã, tên hoặc số thụ lý")
        self.search.setPlaceholderText("Tìm hồ sơ…   Ctrl+K")
        self.search.setToolTip("Nhập từ khóa và nhấn Enter")
        self.search.setMaxLength(160)
        self.search.setMaximumWidth(360)
        self.search.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.search.returnPressed.connect(lambda: search(self.search.text()))
        bar.addWidget(self.search, 4)
        self.create = QPushButton("+ Tạo hồ sơ")
        self.create.setProperty("role", "primary")
        self.create.setAccessibleName("Tạo hồ sơ")
        self.create.setToolTip("Tạo hồ sơ mới · Ctrl+N")
        self.create.clicked.connect(create)
        bar.addWidget(self.create)
        main_column.addWidget(top)
        self.main_column = main_column
        layout.addLayout(main_column, 1)
        self.set_compact(False)

    def set_content(self, widget: QWidget, route: str) -> None:
        if self.content is not None:
            self.main_column.removeWidget(self.content)
            self.content.hide()
            self.content.deleteLater()
        self.content = widget
        self.main_column.addWidget(widget, 1)
        self.activate(route)

    def activate(self, route: str) -> None:
        for key, button in self.buttons.items():
            button.setChecked(key == route)

    def resizeEvent(self, event) -> None:
        self.set_compact(event.size().width() < 940)
        super().resizeEvent(event)

    def set_compact(self, compact: bool) -> None:
        if self.compact == compact:
            return
        self.compact = compact
        self.sidebar.setFixedWidth(66 if compact else 225)
        self.sidebar_body.setFixedWidth(42 if compact else 201)
        self.brand_text.setVisible(not compact)
        self.workspace_text.setVisible(not compact)
        for group in self.groups:
            group.setVisible(not compact)
        actions = [(self.buttons[key], label) for key, label in NAVIGATION] + [(self.lock_button, "Khóa ứng dụng")]
        for button, label in actions:
            button.setText("" if compact else label)
            button.setProperty("compact", "true" if compact else "false")
            button.style().unpolish(button)
            button.style().polish(button)
            button.updateGeometry()
