from datetime import date, timedelta
from pathlib import Path
from secrets import token_bytes
from time import monotonic, sleep

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton

from investigation_manager import backup, persistence
from investigation_manager.case_domain import CaseDraft, CaseFilters
from investigation_manager.case_service import CaseService
from investigation_manager.deadline_domain import calculate, instant, parse_time, urgency
from investigation_manager.deadline_presentation import DeadlinePage, EntryDialog
from investigation_manager.deadline_service import DeadlineService
from investigation_manager.errors import ManagerError
from investigation_manager.presentation import MainWindow
from investigation_manager.workspace import Workspace, prepare_workspace

START = parse_time("31/01/2028 10:00")
END = parse_time("29/02/2028 10:00")


@pytest.fixture
def system(tmp_path: Path):
    engine = persistence.engine_for(tmp_path / "synthetic-deadline.db", token_bytes(32), create=True)
    try:
        actor = persistence.initialize(engine, "synthetic-deadlines", revision=persistence.CASE_REVISION)
        cases = CaseService(engine, actor)
        for code in ("SYN-01", "SYN-02"):
            cases.save(CaseDraft(code, f"Hồ sơ giả lập {code}", "verification", date(2028, 1, 31)))
        persistence.migrate_workspace(engine, "synthetic-deadlines", persistence.CASE_REVISION)
        assert persistence.current_revision(engine) == persistence.REVISION
        assert len(cases.list_cases().rows) == 2
        yield cases, DeadlineService(engine, actor)
    finally:
        engine.dispose()


def get(service, key):
    return next(row for row in service.list_deadlines(state="all") if row["id"] == key)


def test_calendar_arithmetic_and_urgency():
    assert calculate(START, 1, "months", "clamp") == END
    assert calculate(END, 1, "years", "clamp").day == 28
    assert calculate(START, 25, "hours", "strict") == START + timedelta(hours=25)
    assert calculate(START, 1, "days", "strict") == START + timedelta(days=1)
    with pytest.raises(ManagerError, match="không tồn tại"):
        calculate(START, 1, "months", "strict")
    assert urgency(200, 200) == "Đến hạn"
    assert urgency(200, 201) == "Quá hạn"


def test_confirm_extension_and_sort_confirmed_only(system):
    cases, service = system
    first = service.create("SYN-01", "Mốc giả lập", "internal", "Căn cứ giả lập", END)
    second = service.create("SYN-02", "Mốc khác", "legal", "Căn cứ giả lập", END + timedelta(days=2))
    assert get(service, first)["effective_end"] is None
    assert service.counts(instant(END))[2] == 2
    service.decide(first, get(service, first)["pending_id"], True)
    service.decide(second, get(service, second)["pending_id"], True)
    assert cases.list_cases(CaseFilters(sort="deadline")).rows[0].code == "SYN-01"
    current = get(service, first)["current_version"]
    later = END + timedelta(days=4)
    service.revise(first, current, "extension", later, "Lý do giả lập")
    assert get(service, first)["effective_end"] == instant(END)
    assert get(service, first)["proposed_end"] == instant(later)
    service.decide(first, get(service, first)["pending_id"], True)
    assert cases.list_cases(CaseFilters(sort="deadline")).rows[0].code == "SYN-02"
    assert get(service, first)["effective_end"] == instant(later)
    assert service.history(first)[0]["action"] == "confirmed_extension"
    with pytest.raises(ManagerError, match="thay đổi"):
        service.revise(first, current, "extension", later + timedelta(days=1), "Lý do cũ")


def test_only_unique_verified_rule_and_revoke_preserves_confirmed(system):
    _, service = system

    def create():
        return service.create("SYN-01", "Mốc tính", "legal", "Đầu vào giả lập", None, START, "Tiếp nhận")

    def draft():
        service.save_rule("SYN", "Quy tắc giả lập", "verification", "Tiếp nhận", "legal",
                          "months", 1, "clamp", "Văn bản giả lập", date(2028, 1, 1), None)
        return service.rules()[0]["id"]

    rule = draft()
    with pytest.raises(ManagerError, match="nhập mốc thủ công"):
        create()
    service.change_rule(rule, True, "Kiểm chứng giả lập")
    confirmed = create()
    service.decide(confirmed, get(service, confirmed)["pending_id"], True)
    pending = create()
    overlapping = draft()
    service.change_rule(overlapping, True, "Kiểm chứng giả lập")
    with pytest.raises(ManagerError, match="đúng một"):
        create()
    service.change_rule(rule, False, "Thu hồi giả lập")
    with pytest.raises(ManagerError, match="đã thay đổi"):
        service.decide(pending, get(service, pending)["pending_id"], True)
    assert get(service, confirmed)["effective_end"] == instant(END)


def test_alerts_catch_up_snooze_deduplicate_and_clock_review(system, monkeypatch):
    _, service = system
    now = instant(END) + 1
    monkeypatch.setattr("investigation_manager.deadline_service.now_stamp", lambda: now)
    key = service.create("SYN-01", "Nhắc giả lập", "reminder", "Căn cứ giả lập", END)
    service.decide(key, get(service, key)["pending_id"], True)
    service.configure_alerts((30, 10))
    assert service.scan(now=now, steady=1)
    assert service.scan(now=now, steady=1)
    alerts = service.alerts(history=True)
    assert {row["offset_minutes"] for row in alerts} == {30, 10, 0, -1}
    service.mark_alert(alerts[0]["id"], "snooze", 10)
    assert alerts[0]["id"] not in {row["id"] for row in service.alerts()}
    assert not service.scan(now=now - 600, steady=2)
    restarted = DeadlineService(service.engine, service.actor)
    assert not restarted.scan(now=now - 600, steady=1)
    assert service.scan(now=now - 600, steady=2, acknowledge=True)
    assert get(service, key)["effective_end"] == instant(END)
    service.finish(key, get(service, key)["current_version"], "completed", "Đã xong")
    assert not service.alerts()
    assert all(row["superseded_at"] is not None for row in service.alerts(history=True))


def test_qt_add_proposal_and_confirm_it(tmp_path: Path):
    root = tmp_path / "Workspace thời hạn giả lập"
    root.mkdir()
    password = "synthetic-test-password"
    prepare_workspace(root, password)
    workspace = Workspace(root, password)
    workspace.cases.save(CaseDraft("QT-SYN", "Hồ sơ thử", "verification", date(2026, 1, 1)))
    app = QApplication.instance() or QApplication([])
    window = MainWindow(app)
    window.show()

    def wait_for(condition):
        limit = monotonic() + 15
        while not condition() and monotonic() < limit:
            app.processEvents()
            sleep(0.02)
        assert condition()

    try:
        window._opened(root, workspace, None)
        wait_for(lambda: not window.busy)
        window.shell.buttons["deadlines"].click()
        wait_for(lambda: not window.busy)
        page = window.findChild(DeadlinePage)

        def fill():
            dialog = app.activeModalWidget()
            if isinstance(dialog, EntryDialog):
                for index, value in ((0, "QT-SYN"), (1, "Mốc thử"), (3, "Căn cứ thử"), (4, "30/11/2026 10:00")):
                    dialog.inputs[index].setText(value)
                dialog.accept()

        QTimer.singleShot(0, fill)
        next(button for button in page.findChildren(QPushButton) if button.text() == "Thêm đề xuất…").click()
        wait_for(lambda: not window.busy and len(page.rows) == 1)
        assert page.rows[0]["effective_end"] is None
        page.table.selectRow(0)

        def confirm():
            dialog = app.activeModalWidget()
            if dialog is None:
                return
            button = next((item for item in dialog.findChildren(QPushButton) if item.text() == "Xác nhận mốc"), None)
            if button is not None:
                button.click()
            else:
                dialog.reject()

        QTimer.singleShot(0, confirm)
        next(button for button in page.findChildren(QPushButton) if button.text() == "Mở chi tiết").click()
        wait_for(lambda: not window.busy and page.rows[0]["effective_end"] is not None)
        assert page.rows[0]["pending_id"] is None
        window.request_lock()
        wait_for(lambda: not window.busy and window.workspace is None)
    finally:
        window.close()


def test_phase_two_upgrade_makes_checkpoint_and_preserves_cases(tmp_path: Path, monkeypatch):
    root = tmp_path / "Phase 2 giả lập"
    root.mkdir()
    password = "synthetic-test-password"
    initialize = persistence.initialize

    def setup_phase_two(engine, workspace_id):
        actor = initialize(engine, workspace_id, revision=persistence.CASE_REVISION)
        CaseService(engine, actor).save(CaseDraft("PHASE2", "Hồ sơ trước nâng cấp", "verification", date(2026, 1, 1)))
        return actor

    verify = persistence.verify
    with monkeypatch.context() as patch:
        patch.setattr(persistence, "initialize", setup_phase_two)
        patch.setattr(persistence, "verify", lambda engine, key, **kwargs: verify(
            engine, key, revision=persistence.CASE_REVISION, **kwargs
        ))
        prepare_workspace(root, password)
    workspace = Workspace(root, password)
    try:
        checkpoint, _ = workspace.upgrade_checkpoint
        manifest, _ = backup._decrypt(checkpoint.read_bytes(), backup.identity(workspace.recovery_key(password)))
        assert manifest["schema"] == persistence.CASE_REVISION
        assert workspace.cases.list_cases().rows[0].code == "PHASE2"
        assert workspace.deadlines.list_deadlines() == []
    finally:
        workspace.close()
