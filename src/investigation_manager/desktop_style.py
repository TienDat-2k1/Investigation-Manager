from string import Template

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette


COLORS = {
    "canvas": "#f3f6fa",
    "surface": "#ffffff",
    "text": "#17263c",
    "muted": "#4a6079",
    "border": "#d7e0eb",
    "control_border": "#b5c4d5",
    "accent": "#254fc7",
    "accent_hover": "#1c3e9f",
    "accent_soft": "#eaf0fe",
    "selection": "#dde8ff",
    "input": "#f0f4f9",
    "table_header": "#edf2f8",
    "stripe": "#f8fafc",
    "nav": "#14253b",
    "nav_hover": "#203955",
    "nav_selected": "#25466a",
    "nav_text": "#e1ebf7",
    "nav_muted": "#afc1d7",
    "nav_focus": "#9cb9ff",
    "scroll": "#9bb1ca",
}

TONES = {
    "neutral": ("#e9eef5", "#41536a"),
    "info": ("#eaf0fe", "#234a9d"),
    "success": ("#e3f3ed", "#176052"),
    "warning": ("#fff1d5", "#804b0c"),
    "priority": ("#fde9da", "#88400c"),
    "danger": ("#fbe8eb", "#a12535"),
}

STATUS_COLORS = {
    "received": "#3465d9", "active": "#138177", "suspended": "#b8690a", "closed": "#677991",
}

DEADLINE_TONES = {
    "Trong hạn": "success",
    "Chờ xác nhận": "info",
    "Cần lập đề xuất": "info",
    "Sắp đến hạn": "warning",
    "Cần ưu tiên": "priority",
    "Đến hạn": "danger",
    "Quá hạn": "danger",
    "Hoàn thành": "neutral",
    "Đã hủy": "neutral",
}


def desktop_font() -> QFont:
    installed = set(QFontDatabase.families())
    family = next(
        (name for name in ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Arial") if name in installed),
        QFont().family(),
    )
    font = QFont(family)
    font.setPixelSize(14)
    return font


def desktop_palette(inherited: QPalette) -> QPalette:
    palette = QPalette(inherited)
    for role, color in (
        (QPalette.ColorRole.Window, "canvas"),
        (QPalette.ColorRole.WindowText, "text"),
        (QPalette.ColorRole.Base, "surface"),
        (QPalette.ColorRole.AlternateBase, "stripe"),
        (QPalette.ColorRole.Text, "text"),
        (QPalette.ColorRole.Button, "surface"),
        (QPalette.ColorRole.ButtonText, "text"),
        (QPalette.ColorRole.PlaceholderText, "muted"),
        (QPalette.ColorRole.Highlight, "accent"),
        (QPalette.ColorRole.HighlightedText, "surface"),
    ):
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            palette.setColor(group, role, QColor(COLORS[color]))
    return palette


_STYLE_TEMPLATE = Template("""
QMainWindow, QWidget#workspaceShell, QWidget#pageBody,
QWidget#dashboard, QWidget#dashboardScrollBody, QDialog {
    background: $canvas;
    color: $text;
}
QLabel, QCheckBox, QPushButton, QLineEdit, QComboBox, QPlainTextEdit,
QAbstractItemView, QHeaderView, QTabBar, QStatusBar, QToolTip {
    font-family: "$font_family"; font-size: ${font_size}px;
}
QLabel, QCheckBox { color: $text; }
QFrame#sidebar, QWidget#sidebarBody, QScrollArea#sidebarScroll {
    background: $nav;
    border: none;
}
QLabel#brandMark { background: $accent; border-radius: 9px; }
QLabel#brandName { color: $surface; font-size: 14px; font-weight: 700; }
QLabel#brandDetail { color: $nav_muted; font-size: 12px; }
QLabel#navGroup { color: $nav_muted; font-size: 11px; font-weight: 600; }
QPushButton {
    background: $surface; color: $text; border: 1px solid $control_border;
    border-radius: 7px; padding: 6px 12px; min-height: 17px;
}
QPushButton:hover { background: $accent_soft; border-color: $accent; }
QPushButton:focus { border-color: $accent; }
QPushButton:disabled { background: $input; color: $muted; border-color: $border; }
QPushButton[role="nav"] {
    color: $nav_text; background: transparent; border: 1px solid transparent;
    border-radius: 7px; text-align: left; padding: 7px 9px;
}
QPushButton[role="nav"]:hover { background: $nav_hover; color: $surface; }
QPushButton[role="nav"]:checked { background: $nav_selected; color: $surface; font-weight: 600; }
QPushButton[role="nav"]:focus { border-color: $nav_focus; }
QPushButton[role="nav"][compact="true"] { padding: 7px; text-align: center; }
QFrame#topbar { background: $surface; border-bottom: 1px solid $border; }
QLabel#workspaceLabel { font-weight: 600; }
QLabel#pageTitle { color: $text; font-size: 28px; font-weight: 700; }
QLabel#sectionTitle, QLabel#detailTitle { color: $text; font-size: 17px; font-weight: 600; }
QLabel#detailTitle { font-size: 21px; }
QLabel#muted, QLabel#statusNote { color: $muted; }
QLabel[role="error"] { color: $danger_text; }
QLabel#banner {
    background: $accent_soft; color: $info_text; border: 1px solid $border;
    border-radius: 8px; padding: 9px 12px;
}
QLabel#clockWarning {
    background: $warning_bg; color: $warning_text; border: 1px solid $border;
    border-radius: 7px; padding: 8px 10px;
}
QScrollArea#dashScroll, QScrollArea#dashScroll > QWidget > QWidget {
    background: transparent; border: none;
}
QScrollArea#formScroll {
    background: $surface; border: 1px solid $border; border-radius: 7px;
}
QWidget#formScrollViewport, QWidget#formScrollBody {
    background: $surface;
}
QFrame[role="card"] { background: $surface; border: 1px solid $border; border-radius: 10px; }
QPushButton[role="primary"], QDialogButtonBox QPushButton:default {
    background: $accent; border-color: $accent; color: $surface; font-weight: 600;
}
QPushButton[role="primary"]:hover, QPushButton[role="primary"]:focus,
QDialogButtonBox QPushButton:default:hover, QDialogButtonBox QPushButton:default:focus {
    background: $accent_hover; border-color: $accent_hover;
}
QPushButton[role="link"] {
    color: $accent; border-color: transparent; background: transparent; padding: 4px 7px; text-align: left;
}
QPushButton[role="link"]:hover, QPushButton[role="link"]:focus { background: $accent_soft; border-color: $border; }
QPushButton[role="workRow"] {
    text-align: left; border-radius: 5px; border-color: transparent; background: transparent;
    padding: 5px 6px;
}
QPushButton[role="workRow"]:hover, QPushButton[role="workRow"]:focus {
    background: $accent_soft; border-color: $border;
}
QLineEdit, QComboBox, QPlainTextEdit {
    color: $text; background: $surface; border: 1px solid $control_border; border-radius: 6px; padding: 5px 8px;
    selection-background-color: $accent; selection-color: $surface;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: $accent; }
QLineEdit#quickSearch { background: $input; border-color: $border; min-height: 21px; }
QLineEdit#quickSearch:focus { background: $surface; border-color: $accent; }
QComboBox { padding-right: 20px; }
QAbstractItemView {
    background: $surface; alternate-background-color: $stripe; color: $text;
    border: 1px solid $border; border-radius: 7px;
    selection-background-color: $selection; selection-color: $text;
}
QTableView { gridline-color: $border; }
QTableView::item { padding: 4px; }
QHeaderView::section {
    background: $table_header; color: $muted; border: none; padding: 7px 8px; font-weight: 600;
}
QTableWidget#priorityTable { border: none; }
QTabWidget::pane { background: $surface; border: 1px solid $border; border-radius: 7px; }
QTabBar::tab { background: $input; color: $muted; padding: 8px 12px; }
QTabBar::tab:selected { background: $accent_soft; color: $accent; font-weight: 600; }
QTabBar::tab:focus { border: 1px solid $accent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 0; }
QScrollBar::handle:vertical { background: $scroll; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QStatusBar { background: $canvas; color: $text; }
QToolTip { background: $nav; border: 1px solid $nav_selected; color: $surface; padding: 5px; }
""")


def desktop_stylesheet(font: QFont) -> str:
    return _STYLE_TEMPLATE.substitute(
        **COLORS, font_family=font.family(), font_size=font.pixelSize(),
        danger_text=TONES["danger"][1], info_text=TONES["info"][1],
        warning_bg=TONES["warning"][0], warning_text=TONES["warning"][1],
    )
