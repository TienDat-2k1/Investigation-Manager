from datetime import datetime, timedelta
from pathlib import Path
from time import monotonic, sleep

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QScrollArea

from investigation_manager.case_dialogs import CaseForm
from investigation_manager.case_domain import CaseDraft, CaseType
from investigation_manager.case_presentation import CaseBrowser
from investigation_manager.dashboard_view import DashboardView
from investigation_manager.deadline_domain import WORKSPACE_TZ
from investigation_manager.deadline_presentation import DeadlinePage
from investigation_manager.desktop_style import COLORS
from investigation_manager.presentation import MainWindow
from investigation_manager.work_domain import today
from investigation_manager.workspace import Workspace, prepare_workspace


def test_case_form_keeps_light_scroll_surface_on_dark_windows_palette() -> None:
    app = QApplication.instance() or QApplication([])
    original = app.palette()
    dark = QPalette(original)
    dark.setColor(QPalette.ColorRole.Window, QColor("#202020"))
    dark.setColor(QPalette.ColorRole.Base, QColor("#202020"))
    app.setPalette(dark)
    window = MainWindow(app)
    dialog = CaseForm(window, (CaseType("verification", "Vụ việc xác minh", "other", True),), None)
    try:
        dialog.show()
        app.processEvents()
        scroll = dialog.findChild(QScrollArea)
        assert scroll.verticalScrollBar().value() == 0
        for position in (0, scroll.verticalScrollBar().maximum()):
            scroll.verticalScrollBar().setValue(position)
            app.processEvents()
            surface = scroll.viewport().grab().toImage()
            assert surface.pixelColor(3, 3).name() == COLORS["surface"]
    finally:
        dialog.close()
        window.close()
        app.setPalette(original)


def test_shell_routes_live_metrics_search_quick_create_and_lock(tmp_path: Path) -> None:
    root = tmp_path / "Dashboard giả lập"
    root.mkdir()
    password = "synthetic-dashboard-password"
    prepare_workspace(root, password)
    workspace = Workspace(root, password)
    day = today()
    now = datetime.now(WORKSPACE_TZ)
    current = workspace.cases.save(CaseDraft("DEMO-01", "Đối chiếu giả lập", "verification", day))
    workspace.cases.transition(workspace.cases.detail(current)[0], "active", day, "Kịch bản giả lập")
    archived = workspace.cases.save(CaseDraft("DEMO-02", "Hồ sơ lưu trữ", "verification", day))
    workspace.cases.set_archived(workspace.cases.detail(archived)[0], True)
    for title, direction in (("Mốc quá hạn", -1), ("Mốc trong tuần", 1)):
        key = workspace.deadlines.create("DEMO-01", title, "internal", "Căn cứ", now + timedelta(days=direction))
        workspace.deadlines.decide(key, workspace.deadlines.deadline(key)["pending_id"], True)
    workspace.deadlines.create("DEMO-01", "Mốc nháp", "internal", "Căn cứ", now + timedelta(hours=1))
    workspace.work.save_task("DEMO-01", "Công việc giả lập", "", "", None, day, 2, "")

    app = QApplication.instance() or QApplication([])
    window = MainWindow(app)
    window.show()

    def wait_for(condition):
        limit = monotonic() + 15
        while not condition() and monotonic() < limit:
            app.processEvents()
            sleep(.02)
        assert condition()

    try:
        window._opened(root, workspace, None)
        wait_for(lambda: window.dashboard_data is not None)
        shell = window.shell
        dashboard = window.page_widget.findChild(DashboardView)
        assert [card.display_value for card in dashboard.metrics] == ["1", "1", "1", "1"]
        assert dashboard.ring.counts == {"active": 1}
        assert len(dashboard.records) == 2
        assert window.dashboard_data.pending == 1
        dashboard.metrics[2].click()
        wait_for(lambda: not window.busy)
        deadlines = window.page_widget.findChild(DeadlinePage)
        assert deadlines.filter_window.currentData() == "overdue"
        assert len(deadlines.rows) == 1
        assert window.shell is shell and shell.buttons["deadlines"].isChecked()

        window.case_search.activated.emit()
        assert shell.search.hasFocus()
        shell.search.setText("doi chieu")
        shell.search.returnPressed.emit()
        wait_for(lambda: not window.busy)
        browser = window.page_widget.findChild(CaseBrowser)
        assert [row.code for row in browser.model.rows] == ["DEMO-01"]
        assert shell.buttons["cases"].isChecked()

        formed = []
        deadline = monotonic() + 12

        def open_form():
            dialog = app.activeModalWidget()
            if isinstance(dialog, CaseForm):
                formed.append(dialog.windowTitle())
                dialog.reject()
            elif monotonic() < deadline:
                QTimer.singleShot(25, open_form)

        QTimer.singleShot(25, open_form)
        shell.create.click()
        wait_for(lambda: bool(formed) and not window.busy)
        assert formed == ["Thêm hồ sơ"]

        window.resize(738, 680)
        app.processEvents()
        assert shell.compact
        assert shell.buttons["cases"].accessibleName() == "Quản lý hồ sơ"
        shell.lock_button.click()
        wait_for(lambda: window.workspace is None and not window.busy)
        assert window.shell is None and window.dashboard_data is None
    finally:
        window.close()
