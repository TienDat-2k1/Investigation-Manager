import csv
from datetime import date, datetime, timedelta
from pathlib import Path
from secrets import token_bytes
from time import monotonic, sleep

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton

from investigation_manager import backup, persistence
from investigation_manager.calendar_service import CalendarService
from investigation_manager.case_domain import CaseDraft
from investigation_manager.case_service import CaseService
from investigation_manager.deadline_domain import WORKSPACE_TZ
from investigation_manager.deadline_presentation import EntryDialog
from investigation_manager.deadline_service import DeadlineService
from investigation_manager.errors import ManagerError
from investigation_manager.presentation import MainWindow
from investigation_manager.work_domain import today
from investigation_manager.work_presentation import WorkPage
from investigation_manager.work_service import WorkService
from investigation_manager.workspace import Workspace, prepare_workspace


@pytest.fixture
def workspace_parts(tmp_path):
    engine = persistence.engine_for(tmp_path / "synthetic.db", token_bytes(32), create=True)
    actor = persistence.initialize(engine, "synthetic-work", revision=persistence.DEADLINE_REVISION)
    cases = CaseService(engine, actor)
    for code in ("SYN-01", "SYN-02"):
        cases.save(CaseDraft(code, "Hồ sơ giả lập", "verification", date(2026, 1, 1)))
    persistence.migrate_workspace(engine, "synthetic-work", persistence.DEADLINE_REVISION)
    work = WorkService(engine, actor, tmp_path)
    yield cases, work, CalendarService(work), DeadlineService(engine, actor)
    engine.dispose()


def by_id(rows, key):
    return next(row for row in rows if row["id"] == key)


def test_dependencies_checklist_status_and_progress_are_consistent(workspace_parts):
    cases, work, _, _ = workspace_parts
    day = today()
    first = work.save_task("SYN-01", "Việc một", "", "", None, day, 2, "", ("Mục giả lập",))
    second = work.save_task("SYN-01", "Việc hai", "", "", None, day + timedelta(days=1), 1, "")
    foreign = work.save_task("SYN-02", "Hồ sơ khác", "", "", None, day - timedelta(days=1), 3, "")
    assert len(work.tasks(view="today")) == len(work.tasks(view="upcoming")) == len(work.tasks(view="overdue")) == 1
    with pytest.raises(ManagerError, match="cùng hồ sơ"):
        work.set_dependencies(second, 1, (foreign,))
    work.set_dependencies(second, 1, (first,))
    with pytest.raises(ManagerError, match="vòng phụ thuộc"):
        work.set_dependencies(first, 1, (second,))
    with pytest.raises(ManagerError, match="hoàn thành checklist"):
        work.task_status(second, 2, "done", "")
    with pytest.raises(ManagerError, match="hoàn thành checklist"):
        work.task_status(first, 1, "done", "")
    item = work.task_detail(first)[0][0]
    work.set_checklist(first, 1, (item["id"],), ())
    work.task_status(first, 2, "done", "Kết quả giả lập")
    work.task_status(second, 2, "done", "")
    with pytest.raises(ManagerError, match="mở lại"):
        work.task_status(first, 3, "active", "")
    assert work.progress("SYN-01") == (2, 2)
    case = cases.list_cases().rows[0]
    assert case.status == "received"


def test_template_selection_copies_only_chosen_items(workspace_parts):
    _, work, _, _ = workspace_parts
    work.save_template("verification", "Mẫu A", ("A1", "A2"))
    work.save_template("verification", "Mẫu B", ())
    choices = work.templates("SYN-01")
    work.apply_templates("SYN-01", (choices[0]["id"],))
    task = work.tasks("SYN-01")[0]
    assert task["title"] == "Mẫu A"
    assert [item["label"] for item in work.task_detail(task["id"])[0]] == ["A1", "A2"]
    assert len(work.tasks("SYN-01")) == 1


def test_follow_up_and_received_do_not_modify_deadline(workspace_parts):
    _, work, calendar, deadlines = workspace_parts
    day = today()
    end = datetime.combine(day, datetime.min.time(), WORKSPACE_TZ) + timedelta(hours=13)
    deadline_id = deadlines.create("SYN-01", "Mốc giả lập", "legal", "Căn cứ giả lập", end)
    deadlines.decide(deadline_id, deadlines.deadline(deadline_id)["pending_id"], True)
    before = deadlines.deadline(deadline_id)["effective_end"]
    work.save_result("SYN-01", "Yêu cầu giả lập", "Đơn vị thử", "01", day, day, day, day, deadline_id)
    item = work.results()[0]
    assert work.follow_count() == 1
    assert {row["source"] for row in calendar.agenda(day, "day")} == {"deadline", "required", "expected", "follow"}
    work.follow_up(item["id"], item["version"], day, "Đã liên hệ", day + timedelta(days=1))
    assert work.follow_count() == 0
    work.close_result(item["id"], item["version"] + 1, "received", day, "Phản hồi giả lập")
    assert not work.results()
    assert work.results(state="received")[0]["follow_count"] == 1
    assert work.follow_history(item["id"])[0]["note"] == "Đã liên hệ"
    assert deadlines.deadline(deadline_id)["effective_end"] == before
    assert {"result_sent", "result_followed", "result_received", "deadline_confirmed_initial"} <= {
        row["kind"] for row in work.timeline("SYN-01")
    }


def test_calendar_modes_move_one_occurrence_and_keep_other_dates(workspace_parts):
    _, _, calendar, _ = workspace_parts
    jan, feb, mar = date(2028, 1, 31), date(2028, 2, 29), date(2028, 3, 31)
    calendar.save_series("SYN-01", "Họp giả lập", jan, "09:30", "monthly", mar)
    row = calendar.agenda(feb, "month", "SYN-01", "personal")[0]
    assert row["day"] == feb.isoformat()
    moved = date(2028, 3, 1)
    calendar.save_occurrence(row["id"], row["version"], feb, moved, "10:00", "Họp dời")
    assert calendar.agenda(feb, "day") == []
    assert [(item["title"], item["at"]) for item in calendar.agenda(moved, "week")] == [("Họp dời", "10:00")]
    assert calendar.agenda(mar, "agenda")[0]["title"] == "Họp giả lập"
    with pytest.raises(ManagerError, match="ngoại lệ"):
        calendar.save_series("SYN-01", "Đổi chuỗi", jan, "09:30", "none", None,
                             event_id=row["id"], version=row["version"] + 1)


def test_timeline_append_only_and_csv_formula_safety(workspace_parts):
    _, work, _, _ = workspace_parts
    day = today()
    work.manual_event("SYN-01", "manual_document", day, "=1+1")
    original = work.timeline("SYN-01", day, day)[0]
    work.manual_event("SYN-01", "correction", day, "Nội dung mới", original["id"])
    events = work.timeline("SYN-01", day, day)
    assert any(row["detail"] == "=1+1" for row in events)
    assert next(row for row in events if row["kind"] == "correction")["corrects_id"] == original["id"]
    with work.export_timeline("SYN-01", day, day).open(encoding="utf-8-sig", newline="") as source:
        records = list(csv.DictReader(source))
    assert any(row["Nội dung"] == "'=1+1" for row in records)


def test_phase_three_checkpoint_and_qt_work_entry(tmp_path: Path, monkeypatch):
    root = tmp_path / "Phase 3 giả lập"
    root.mkdir()
    password = "synthetic-work-password"
    initialize, verify = persistence.initialize, persistence.verify

    def initialize_old(engine, key):
        actor = initialize(engine, key, revision=persistence.DEADLINE_REVISION)
        CaseService(engine, actor).save(CaseDraft("QT-WORK", "Hồ sơ giả lập", "verification", date(2026, 1, 1)))
        DeadlineService(engine, actor).create("QT-WORK", "Mốc giả lập", "legal", "Căn cứ giả lập", datetime.now(WORKSPACE_TZ))
        return actor

    with monkeypatch.context() as patch:
        patch.setattr(persistence, "initialize", initialize_old)
        patch.setattr(persistence, "verify", lambda engine, key, **kw: verify(
            engine, key, revision=persistence.DEADLINE_REVISION, **kw
        ))
        prepare_workspace(root, password)
    workspace = Workspace(root, password)
    path, _ = workspace.upgrade_checkpoint
    manifest, _ = backup._decrypt(path.read_bytes(), backup.identity(workspace.recovery_key(password)))
    assert manifest["schema"] == persistence.DEADLINE_REVISION
    assert workspace.deadlines.list_deadlines()[0]["title"] == "Mốc giả lập"

    app = QApplication.instance() or QApplication([])
    window = MainWindow(app)
    window.show()

    def wait(condition):
        limit = monotonic() + 15
        while not condition() and monotonic() < limit:
            app.processEvents()
            sleep(0.02)
        assert condition()

    try:
        window._opened(root, workspace, None)
        window.shell.buttons["tasks"].click()
        wait(lambda: not window.busy)
        page = window.findChild(WorkPage)

        def fill():
            dialog = app.activeModalWidget()
            if isinstance(dialog, EntryDialog):
                dialog.inputs[0].setText("QT-WORK")
                dialog.inputs[1].setText("Công việc giả lập")
                dialog.accept()

        QTimer.singleShot(0, fill)
        next(button for button in page.findChildren(QPushButton) if button.text() == "Thêm công việc…").click()
        wait(lambda: not window.busy and len(page.rows) == 1)
        page.task_layout.setCurrentIndex(page.task_layout.findData("board"))
        assert page.board[0].count() == 1
        window.request_lock()
        wait(lambda: not window.busy and window.workspace is None)
    finally:
        window.close()
