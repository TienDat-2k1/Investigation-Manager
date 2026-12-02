import ctypes
import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QPushButton, QVBoxLayout, QWidget,
)

from .backup import identity
from .case_presentation import CaseBrowser
from .dashboard import DashboardSnapshot, read_dashboard
from .dashboard_view import DashboardView, card
from .deadline_presentation import DeadlinePage
from .desktop_style import desktop_font, desktop_palette, desktop_stylesheet
from .errors import ManagerError
from .workspace import Workspace, prepare_workspace
from .work_presentation import WORK_MODES, WorkPage
from .workspace_shell import WorkspaceShell

IDLE_SECONDS = 300
WTS_SESSION_LOCK = 7
WM_WTSSESSION_CHANGE = 0x02B1


class AccessDialog(QDialog):
    def __init__(self, mode: str, root: Path | None, parent: QWidget) -> None:
        super().__init__(parent)
        self.mode = mode
        titles = {"open": "Mở workspace", "create": "Thiết lập workspace", "restore": "Phục hồi bản sao lưu"}
        self.setWindowTitle(titles[mode])
        self.setMinimumWidth(520)
        self.form = QFormLayout(self)
        self.directory = self.path_row("Thư mục workspace", directories=True)
        if root is not None:
            self.directory.setText(str(root))
        if mode == "restore":
            self.source = self.path_row("Tệp bản sao lưu", directories=False)
            self.digest = self.field("SHA-256 từ danh mục tin cậy", limit=64)
            self.identity = self.field("Khóa riêng phục hồi age", secret=True)
        self.password = self.field("Mật khẩu cục bộ", secret=True, limit=256)
        if mode != "open":
            self.confirmation = self.field("Nhập lại mật khẩu", secret=True, limit=256)
            self.approved = QCheckBox("Đích đã được cơ quan duyệt. Ổ đĩa và quyền truy cập đã được bảo vệ.")
            self.form.addRow(self.approved)

        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setProperty("role", "error")
        self.form.addRow(self.error)
        buttons = QDialogButtonBox()
        buttons.addButton("Tiếp tục", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Hủy", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        if self.directory.text():
            self.password.setFocus()

    def field(self, title: str, *, secret: bool = False, limit: int = 1024) -> QLineEdit:
        field = QLineEdit()
        field.setMaxLength(limit)
        if secret:
            field.setEchoMode(QLineEdit.EchoMode.Password)
        self.form.addRow(title, field)
        return field

    def path_row(self, title: str, *, directories: bool) -> QLineEdit:
        field = QLineEdit()
        button = QPushButton("Chọn…")

        def choose() -> None:
            initial = field.text() or str(Path.home())
            if directories:
                path = QFileDialog.getExistingDirectory(self, title, initial)
            else:
                path, _ = QFileDialog.getOpenFileName(self, title, initial, "Bản sao lưu (*.age)")
            if path:
                field.setText(path)

        button.clicked.connect(choose)
        layout = QHBoxLayout()
        layout.addWidget(field, 1)
        layout.addWidget(button)
        self.form.addRow(title, layout)
        return field

    def validate(self) -> None:
        error = ""
        if not self.directory.text().strip() or not self.password.text():
            error = "Hãy điền thư mục và mật khẩu."
        elif self.mode != "open":
            if not self.approved.isChecked():
                error = "Hãy xác nhận thư mục lưu trữ đã được bảo vệ."
            elif len(self.password.text()) < 12 or self.password.text() != self.confirmation.text():
                error = "Mật khẩu phải có ít nhất 12 ký tự và hai lần nhập phải trùng."
            elif self.mode == "restore" and not all(field.text().strip() for field in (self.source, self.digest, self.identity)):
                error = "Hãy điền tệp, mã SHA-256 và khóa riêng phục hồi."
            elif self.mode == "restore":
                try:
                    identity(self.identity.text())
                except ManagerError as issue:
                    error = str(issue)
        if error:
            self.error.setText(error)
        else:
            self.accept()

    def operation(self) -> tuple[Path, Callable[[], Workspace]]:
        directory = Path(self.directory.text().strip())
        password = self.password.text()
        self.password.clear()
        if self.mode == "open":
            return directory, lambda: Workspace(directory, password)
        self.confirmation.clear()
        recovery = None
        if self.mode == "restore":
            recovery = (Path(self.source.text().strip()), self.digest.text(), self.identity.text())
            self.identity.clear()

        def prepare_and_open() -> Workspace:
            prepare_workspace(directory, password, recovery=recovery)
            return Workspace(directory, password)

        return directory, prepare_and_open


class WorkerSignals(QObject):
    completed = Signal(object, object)
    deadline_status = Signal(object, object)


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        font = desktop_font()
        self.setFont(font)
        self.setPalette(desktop_palette(self.palette()))
        self.setStyleSheet(desktop_stylesheet(font))
        self.workspace: Workspace | None = None
        self.last_root: Path | None = None
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="workspace")
        self.signals = WorkerSignals(self)
        self.signals.completed.connect(self._complete, Qt.ConnectionType.QueuedConnection)
        self.signals.deadline_status.connect(self._deadline_status_done, Qt.ConnectionType.QueuedConnection)
        self.busy = False
        self.deadline_polling = False
        self.dashboard_data: DashboardSnapshot | None = None
        self.page_widget: QWidget | None = None
        self.shell: WorkspaceShell | None = None
        self.route = ""
        self.lock_pending = False
        self.exit_pending = False
        self.last_activity = time.monotonic()
        self.session_window = None
        self.setWindowTitle("Investigation Manager · Trợ lý quản lý công tác điều tra")
        self.setMinimumSize(620, 450)
        self.resize(1180, 760)
        status_bar = self.statusBar()
        status_bar.setSizeGripEnabled(False)
        status_bar.messageChanged.connect(lambda message: status_bar.setVisible(bool(message)))
        status_bar.hide()
        self.app.installEventFilter(self)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._check_idle)
        self.timer.start()
        self.deadline_timer = QTimer(self)
        self.deadline_timer.setInterval(60_000)
        self.deadline_timer.timeout.connect(self._poll_deadlines)
        self.deadline_timer.start()
        self.case_search = QShortcut(QKeySequence("Ctrl+K"), self)
        self.case_search.activated.connect(self._focus_case_search)
        self.case_create = QShortcut(QKeySequence("Ctrl+N"), self)
        self.case_create.activated.connect(self._quick_create)
        self._show_access()

    def watch_windows_session(self) -> None:
        self.session_window = int(self.winId())
        wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
        wts.WTSRegisterSessionNotification.argtypes = [wintypes.HWND, wintypes.DWORD]
        wts.WTSRegisterSessionNotification.restype = wintypes.BOOL
        if not wts.WTSRegisterSessionNotification(self.session_window, 0):
            self.session_window = None
            self.statusBar().showMessage("Không theo dõi được khóa Windows. Khóa do không hoạt động vẫn bật.")

    def nativeEvent(self, event_type, message):
        event = wintypes.MSG.from_address(int(message))
        if event.message == WM_WTSSESSION_CHANGE and event.wParam == WTS_SESSION_LOCK:
            self.request_lock()
        return super().nativeEvent(event_type, message)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel, QEvent.Type.TouchBegin):
            self.last_activity = time.monotonic()
        return super().eventFilter(watched, event)

    def _check_idle(self) -> None:
        if self.workspace is not None and time.monotonic() - self.last_activity >= IDLE_SECONDS:
            self.request_lock()

    def _page(self, title: str, detail: str, *, route: str = "") -> QVBoxLayout:
        widget = QWidget()
        widget.setObjectName("pageBody")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(22, 15, 22, 16)
        layout.setSpacing(11)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        if detail:
            label = QLabel(detail)
            label.setObjectName("banner" if route else "message")
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(label)
        self.page_widget, self.route = widget, route
        if route:
            if self.shell is None:
                self.shell = WorkspaceShell(self._navigate, self._quick_search, self._quick_create, self.request_lock)
                self.setCentralWidget(self.shell)
            self.shell.set_content(widget, "deadlines" if route == "rules" else route)
        else:
            if self.shell is not None:
                self.shell.hide()
                self.shell = None
            self.setCentralWidget(widget)
        return layout

    @staticmethod
    def button(layout: QVBoxLayout, label: str, action: Callable[[], None]) -> None:
        button = QPushButton(label)
        button.setMinimumHeight(36)
        button.clicked.connect(action)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

    def _show_access(self, message: str | None = None) -> None:
        self.statusBar().clearMessage()
        layout = self._page("Investigation Manager", message or "Mở workspace cục bộ để tiếp tục.")
        self.button(layout, "Mở workspace…", lambda: self._access("open"))
        self.button(layout, "Thiết lập workspace…", lambda: self._access("create"))
        self.button(layout, "Phục hồi bản sao lưu…", lambda: self._access("restore"))
        layout.addStretch()

    def _show_workspace(
        self, *, message: str = "",
        backup_result: tuple[Path, str] | None = None,
    ) -> None:
        self.statusBar().clearMessage()
        layout = self._page("Tổng quan công tác", message, route="dashboard")
        if backup_result is not None:
            layout.addWidget(self._backup_receipt(backup_result))
        dashboard = DashboardView(
            lambda state: self._show_cases(status=state),
            lambda window: self._show_deadlines(window=window),
            lambda key, code: self._show_deadlines(code=code, open_id=key),
            lambda: self._show_work(task_view="today"),
            lambda task: self._show_work(code=task["case_code"], task_view="today", open_task=task),
            lambda: self._show_work("results", result_view="follow"),
        )
        layout.addWidget(dashboard, 1)
        if self.dashboard_data is not None:
            dashboard.update_data(self.dashboard_data)

    @staticmethod
    def _backup_receipt(result: tuple[Path, str]) -> QLabel:
        path, digest = result
        label = QLabel(f"{path.name}\nSHA-256 · {digest}\nHãy lưu mã vào danh mục tin cậy.")
        label.setObjectName("banner")
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        label.setAccessibleName("Tên tệp sao lưu và mã SHA-256")
        label.setWordWrap(True)
        return label

    def _show_security(
        self, *, verified: str | None = None, message: str = "", backup_result: tuple[Path, str] | None = None,
    ) -> None:
        if self.workspace is None or self.busy:
            return
        layout = self._page("Sao lưu và bảo mật", message, route="security")
        frame, contents = card("Bản sao lưu")
        status = verified or (self.dashboard_data.backup_status if self.dashboard_data else None)
        backup_label = QLabel(f"Sao lưu xác minh gần nhất · {status or 'Chưa có'}")
        backup_label.setObjectName("backup-status")
        contents.addWidget(backup_label)
        if backup_result is not None:
            contents.addWidget(self._backup_receipt(backup_result))
        self.button(contents, "Tạo bản sao lưu", self._backup)
        self.button(contents, "Xem khóa phục hồi…", self._request_recovery_key)
        layout.addWidget(frame)
        self.button(layout, "Khóa ứng dụng", self.request_lock)
        layout.addStretch()
        self._poll_deadlines()

    def _navigate(self, route: str) -> None:
        if self.shell is None:
            return
        if self.busy or self.lock_pending or self.exit_pending:
            self.shell.activate("deadlines" if self.route == "rules" else self.route)
            return
        if route in WORK_MODES:
            code = ""
            if self.route in WORK_MODES:
                current = self.page_widget.findChild(WorkPage)
                if current is not None:
                    code = current.code.text()
            self._show_work(route, code=code)
            return
        action = {
            "dashboard": self._dashboard,
            "cases": self._show_cases,
            "deadlines": self._show_deadlines,
            "alerts": lambda: self._show_deadlines("alerts"),
            "security": self._show_security,
        }
        action[route]()

    def _quick_search(self, query: str) -> None:
        self._show_cases(query=query, focus_search=True)

    def _quick_create(self) -> None:
        self._show_cases(create=True)

    def _submit_page(self, owner: QWidget, operation: Callable, callback: Callable) -> None:
        def finished(value, error):
            if not self.lock_pending and not self.exit_pending and self.page_widget is owner:
                callback(value, error)
        self._submit(operation, finished)

    def _show_cases(
        self, *, focus_search: bool = False, query: str = "", status: str | None = None, create: bool = False,
    ) -> None:
        if self.workspace is None or self.busy:
            return
        layout = self._page("Quản lý hồ sơ", "", route="cases")
        owner = self.page_widget
        browser = CaseBrowser(
            self.workspace, lambda operation, done: self._submit_page(owner, operation, done),
            owner, open_deadlines=lambda code: self._show_deadlines(code=code),
            open_work=lambda code: self._show_work(code=code),
        )
        browser.focus_on_load = focus_search
        browser.create_on_load = create
        browser.search.setText(query)
        browser.status.setCurrentIndex(max(0, browser.status.findData(status)))
        layout.addWidget(browser, 1)
        browser.initialize()

    def _show_deadlines(
        self, mode: str = "deadlines", *, code: str = "", window: str = "all", open_id: int | None = None,
    ) -> None:
        if self.workspace is None or self.busy:
            return
        titles = {"deadlines": "Thời hạn", "rules": "Quy tắc thời hạn", "alerts": "Thông báo thời hạn"}
        layout = self._page(titles[mode], "", route=mode)
        owner = self.page_widget
        navigation = QHBoxLayout()
        for label, handler in (
            *((title, lambda key=key: self._show_deadlines(key)) for key, title in titles.items() if key != mode),
        ):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, action=handler: action())
            navigation.addWidget(button)
        navigation.addStretch()
        layout.addLayout(navigation)
        page = DeadlinePage(self.workspace, lambda operation, done: self._submit_page(owner, operation, done),
                            mode=mode, code=code, window=window, open_id=open_id, parent=owner)
        layout.addWidget(page, 1)
        page.refresh()

    def _show_work(self, mode: str = "tasks", *, code: str = "", task_view: str = "all",
                   result_view: str = "waiting", open_task: dict | None = None) -> None:
        if self.workspace is None or self.busy:
            return
        layout = self._page(WORK_MODES[mode], "", route=mode)
        owner = self.page_widget
        page = WorkPage(self.workspace, lambda operation, done: self._submit_page(owner, operation, done),
                        mode=mode, code=code, task_view=task_view, result_view=result_view,
                        open_task=open_task, parent=owner)
        layout.addWidget(page, 1)
        page.refresh()

    def _poll_deadlines(self) -> None:
        workspace = self.workspace
        if workspace is None or self.deadline_polling or self.lock_pending or self.exit_pending:
            return
        self.deadline_polling = True

        future = self.pool.submit(read_dashboard, workspace)
        future.add_done_callback(lambda result: self.signals.deadline_status.emit(workspace, result))

    def _deadline_status_done(self, workspace: Workspace, future: Future) -> None:
        self.deadline_polling = False
        if workspace is not self.workspace or self.lock_pending or self.exit_pending:
            return
        dashboard = self.page_widget.findChild(DashboardView) if self.page_widget is not None else None
        try:
            self.dashboard_data = future.result()
        except Exception:
            if dashboard is not None:
                dashboard.set_error()
            return
        if dashboard is not None:
            dashboard.update_data(self.dashboard_data)
        backup_status = self.page_widget.findChild(QLabel, "backup-status") if self.page_widget is not None else None
        if backup_status is not None:
            backup_status.setText(f"Sao lưu xác minh gần nhất · {self.dashboard_data.backup_status or 'Chưa có'}")

    def _focus_case_search(self) -> None:
        if self.shell is not None:
            self.shell.search.setFocus()
            self.shell.search.selectAll()

    def _dashboard(self) -> None:
        if self.workspace is None or self.busy:
            return
        self._show_workspace()
        self._poll_deadlines()

    def _submit(self, operation: Callable, callback: Callable) -> None:
        self.busy = True
        future = self.pool.submit(operation)
        future.add_done_callback(lambda result: self.signals.completed.emit(result, callback))

    def _complete(self, future: Future, callback: Callable) -> None:
        self.busy = False
        try:
            try:
                result = future.result()
            except ManagerError as error:
                callback(None, str(error))
            except PermissionError:
                callback(None, "Windows từ chối truy cập. Hãy kiểm tra quyền đọc và ghi của thư mục hoặc tệp đã chọn.")
            except Exception:
                callback(None, "Không hoàn tất được thao tác. Hãy kiểm tra dữ liệu và quyền truy cập.")
            else:
                callback(result, None)
        finally:
            if self.lock_pending or self.exit_pending:
                self.request_lock()
                if self.exit_pending and not self.busy:
                    self.close()

    def _access(self, mode: str) -> None:
        dialog = AccessDialog(mode, self.last_root if mode == "open" else None, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            dialog.deleteLater()
            return
        directory, operation = dialog.operation()
        dialog.deleteLater()
        self._page("Đang mở workspace", "Đang xác minh thông tin và mở cơ sở dữ liệu.")
        self._submit(operation, lambda workspace, error: self._opened(directory, workspace, error))

    def _opened(self, directory: Path, workspace: Workspace | None, error: str | None) -> None:
        if workspace is None:
            if not self.lock_pending:
                self._show_access(error)
            return
        self.workspace = workspace
        self.dashboard_data = None
        self.last_root = directory
        self.last_activity = time.monotonic()
        if not self.lock_pending and not self.exit_pending:
            self._poll_deadlines()
            checkpoint = workspace.upgrade_checkpoint
            if checkpoint is None:
                self._dashboard()
            else:
                self._show_workspace(
                    message="Workspace đã nâng cấp. Đã xác minh bản sao trước khi đổi schema.",
                    backup_result=checkpoint,
                )

    def _backup(self) -> None:
        if self.workspace is None or self.busy:
            return
        layout = self._page("Đang sao lưu", "Đang tạo và kiểm tra bản sao lưu.", route="security")
        self.button(layout, "Khóa ứng dụng", self.request_lock)
        layout.addStretch()
        self._submit(self.workspace.save_backup, self._backup_finished)

    def _request_recovery_key(self) -> None:
        if self.workspace is None or self.busy:
            return
        password, accepted = QInputDialog.getText(
            self, "Xác nhận mật khẩu", "Nhập mật khẩu workspace để xem khóa phục hồi.",
            QLineEdit.EchoMode.Password,
        )
        if not accepted or self.workspace is None or self.busy:
            return
        workspace = self.workspace
        self._submit(lambda: workspace.recovery_key(password), self._show_recovery_key)

    def _show_recovery_key(self, key: str | None, error: str | None) -> None:
        if self.lock_pending or self.exit_pending:
            return
        if key is None:
            self.statusBar().showMessage(error or "", 10000)
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Khóa phục hồi bản sao lưu")
        dialog.setMinimumWidth(620)
        layout = QVBoxLayout(dialog)
        message = QLabel("Lưu khóa riêng ở nơi bảo mật, tách khỏi máy này và bản sao lưu.")
        message.setWordWrap(True)
        layout.addWidget(message)
        field = QLineEdit(key)
        field.setAccessibleName("Khóa riêng phục hồi")
        field.setReadOnly(True)
        field.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(field)
        reveal = QCheckBox("Hiện khóa riêng")
        reveal.toggled.connect(lambda checked: field.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        ))
        layout.addWidget(reveal)
        buttons = QDialogButtonBox()
        buttons.addButton("Đóng", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()
        field.clear()
        dialog.deleteLater()

    def _backup_finished(self, result: tuple[Path, str] | None, error: str | None) -> None:
        if self.lock_pending or self.exit_pending:
            return
        if result is None:
            self._show_security(message=error or "")
            return
        self._show_security(verified="Vừa xong", message="Bản sao lưu đã xác minh.", backup_result=result)

    def request_lock(self) -> None:
        self.dashboard_data = None
        for widget in self.app.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                owner = widget.parent()
                while owner is not None and owner is not self:
                    owner = owner.parent()
                if owner is self:
                    widget.reject()
        if self.busy:
            self.lock_pending = True
            self._page("Đang khóa", "Đang chờ thao tác hiện tại kết thúc an toàn.")
            return
        self.lock_pending = False
        if self.workspace is not None:
            workspace, self.workspace = self.workspace, None
            self._page("Đang khóa", "")
            self._submit(workspace.close, lambda _, error: self._show_access(error or "Workspace đã khóa."))
        else:
            self._show_access("Workspace đã khóa.")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.busy or self.workspace is not None:
            event.ignore()
            self.exit_pending = True
            self.request_lock()
            return
        if self.session_window is not None:
            wts = ctypes.WinDLL("wtsapi32")
            wts.WTSUnRegisterSessionNotification.argtypes = [wintypes.HWND]
            wts.WTSUnRegisterSessionNotification(self.session_window)
        self.app.removeEventFilter(self)
        self.pool.shutdown(wait=False, cancel_futures=True)
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Investigation Manager")
    if sys.argv[1:] == ["--self-test"]:
        from .self_test import run
        return run(app)
    window = MainWindow(app)
    window.show()
    window.watch_windows_session()
    return app.exec()
