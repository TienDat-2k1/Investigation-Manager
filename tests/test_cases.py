import hashlib
from dataclasses import replace
from datetime import date
from pathlib import Path
from secrets import token_bytes
from time import monotonic, sleep
from uuid import uuid4

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton
from pyrage import x25519

from investigation_manager import authentication, backup, persistence
from investigation_manager.case_dialogs import CaseDetailDialog, CaseForm
from investigation_manager.case_domain import CaseDraft, CaseFilters
from investigation_manager.case_presentation import CaseBrowser
from investigation_manager.case_service import CaseService
from investigation_manager.errors import ManagerError
from investigation_manager.presentation import MainWindow
from investigation_manager.windows import UserProtector
from investigation_manager.workspace import Workspace, _structure, prepare_workspace

PASSWORD = "synthetic-password-0002"
RECEIVED = date(2026, 11, 20)
ASSIGNED = date(2026, 11, 21)
EFFECTIVE = date(2026, 11, 24)


@pytest.fixture
def cases(tmp_path: Path):
    engine = persistence.engine_for(tmp_path / "synthetic.db", token_bytes(32), create=True)
    try:
        yield CaseService(engine, persistence.initialize(engine, str(uuid4())))
    finally:
        engine.dispose()


@pytest.fixture
def draft() -> CaseDraft:
    return CaseDraft(
        "TEST-01", "Đối chiếu giả lập", "verification", RECEIVED,
        filing_number="TL-003", assigned_on=ASSIGNED, owner="Cán bộ giả lập",
        unit="Đơn vị giả lập", tags=("Theo dõi", "Đợt A", "Theo dõi"),
    )


def test_create_edit_validate_search_and_keep_history(cases, draft) -> None:
    case_id = cases.save(draft)
    entry, events, older = cases.detail(case_id)
    assert not older
    assert [(item.kind, item.occurred_on) for item in events] == [("assigned", ASSIGNED), ("received", RECEIVED)]
    assert entry.draft.tags == ("Theo dõi", "Đợt A")
    for query in ("Đối chiếu", "doi chieu", "tl-003", "xac minh", "test-01 dot", "tiep nhan", "theo doi"):
        assert [row.id for row in cases.list_cases(CaseFilters(query=query)).rows] == [case_id]
    assert not cases.list_cases(CaseFilters(query="không tồn tại")).rows
    with pytest.raises(ManagerError, match="đã tồn tại"):
        cases.save(replace(draft, code="test-01"))
    with pytest.raises(ManagerError, match="Ngày phân công"):
        cases.save(replace(draft, code="TEST-02", assigned_on=date(2026, 11, 19)))
    cases.save(replace(draft, title="Nội dung mới", notes="Ghi chú giả lập"), entry)
    updated, events, _ = cases.detail(case_id)
    assert updated.row_version == 2 and updated.draft.title == "Nội dung mới"
    assert events[0].kind == "edited" and "Đối chiếu giả lập → Nội dung mới" in events[0].detail
    with pytest.raises(ManagerError, match="đã thay đổi"):
        cases.save(replace(draft, title="Nội dung cũ"), entry)
    with cases.engine.connect() as connection:
        actions = connection.execute(persistence.audit_logs.select().with_only_columns(
            persistence.audit_logs.c.action
        )).scalars().all()
    assert actions.count("case_created") == actions.count("case_edited") == 1


def test_transition_pin_archive_restore_and_filters(cases, draft) -> None:
    case_id = cases.save(draft)
    detail = lambda: cases.detail(case_id)[0]
    with pytest.raises(ManagerError, match="Không thể chuyển"):
        cases.transition(detail(), "closed", EFFECTIVE, "Giả lập")
    cases.transition(detail(), "active", EFFECTIVE, "Bắt đầu")
    with pytest.raises(ManagerError, match="Ngày hiệu lực"):
        cases.transition(detail(), "suspended", RECEIVED, "Lùi ngày")
    cases.transition(detail(), "suspended", EFFECTIVE, "Tạm dừng")
    cases.transition(detail(), "active", EFFECTIVE, "Tiếp tục")
    cases.transition(detail(), "closed", EFFECTIVE, "Hoàn tất")
    assert detail().closed_on == EFFECTIVE
    cases.transition(detail(), "active", EFFECTIVE, "Mở lại")
    assert detail().closed_on is None
    cases.set_pinned(detail(), True)
    cases.set_archived(detail(), True)
    assert not cases.list_cases().rows
    archived = cases.list_cases(CaseFilters(visibility="archived", status="active", priority=2))
    assert archived.rows[0].pinned
    with pytest.raises(ManagerError, match="khôi phục"):
        cases.set_pinned(detail(), False)
    cases.set_archived(detail(), False)
    assert cases.list_cases(CaseFilters(type_id="verification")).rows[0].id == case_id
    _, events, _ = cases.detail(case_id)
    assert [event.kind for event in events[:6]] == [
        "unarchived", "archived", "pinned", "reopened", "status_changed", "resumed"
    ]


def test_custom_and_disabled_case_types(cases, draft) -> None:
    cases.save_type("Loại thử nghiệm", "other", True)
    custom = next(item for item in cases.list_types() if item.name == "Loại thử nghiệm")
    case_id = cases.save(replace(draft, type_id=custom.id))
    cases.save_type("Loại mới giả lập", "source", False, custom.id)
    with pytest.raises(ManagerError, match="đang sử dụng"):
        cases.save(replace(draft, code="NEW", type_id=custom.id))
    entry = cases.detail(case_id)[0]
    assert entry.type_name == "Loại mới giả lập"
    cases.save(replace(entry.draft, title="Đã sửa"), entry)
    assert cases.list_cases(CaseFilters(query="loai moi gia lap")).rows[0].id == case_id
    with pytest.raises(ManagerError, match="đã tồn tại"):
        cases.save_type("LOẠI MỚI GIẢ LẬP", "other", True)


@pytest.mark.parametrize("sort", ["priority", "updated", "received"])
def test_cursor_keeps_same_rank_rows_across_pages(cases, draft, sort) -> None:
    ids = set()
    for number in range(52):
        ids.add(cases.save(replace(draft, code=f"SYN-{number:03d}", tags=())))
    pinned = cases.list_cases().rows[-1]
    cases.set_pinned(cases.detail(pinned.id)[0], True)
    filters = CaseFilters(sort=sort)
    first = cases.list_cases(filters)
    second = cases.list_cases(filters, first.next_cursor)
    assert first.rows[0].id == pinned.id
    assert len(first.rows) == 50 and len(second.rows) == 2 and second.next_cursor is None
    assert {row.id for row in (*first.rows, *second.rows)} == ids


@pytest.fixture
def old_workspace(tmp_path: Path):
    root = tmp_path / "Phase 1 giả lập"
    root.mkdir()
    data = root / "vault"
    data.mkdir()
    _structure(data)
    db = data / "database" / "investigation.db"
    recovery_key = x25519.Identity.generate()
    public = str(recovery_key.to_public())
    vault = authentication.VaultSecrets(str(uuid4()), token_bytes(32), str(x25519.Identity.generate()), public)
    engine = persistence.engine_for(db, vault.db_key, create=True)
    try:
        actor = persistence.initialize(engine, vault.workspace_id, revision=persistence.FOUNDATION_REVISION)
    finally:
        engine.dispose()
    authentication.configure(data / "config" / "vault.bin", PASSWORD, vault, UserProtector())
    return root, db, actor, vault, recovery_key


def test_upgrade_makes_readable_phase_one_checkpoint_and_restores_it(old_workspace, tmp_path: Path) -> None:
    root, _, actor, vault, recovery_key = old_workspace
    workspace = Workspace(root, PASSWORD)
    try:
        checkpoint, digest = workspace.upgrade_checkpoint
        assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == digest
        manifest, _ = backup._decrypt(checkpoint.read_bytes(), recovery_key)
        assert manifest["schema"] == persistence.FOUNDATION_REVISION
        assert workspace.actor == actor
        assert persistence.current_revision(workspace.engine) == persistence.REVISION
        assert not workspace.cases.list_cases().rows
    finally:
        workspace.close()
    Workspace(root, PASSWORD).close()
    assert len(list((root / "vault" / "backups").glob("*.age"))) == 1
    target = tmp_path / "Phục hồi giả lập"
    target.mkdir()
    prepare_workspace(target, PASSWORD, vault.recovery_recipient, recovery=(checkpoint, digest, str(recovery_key)))
    restored = Workspace(target, PASSWORD)
    try:
        assert restored.actor == actor
        assert persistence.current_revision(restored.engine) == persistence.REVISION
        assert not restored.cases.list_cases().rows
    finally:
        restored.close()


def test_failed_checkpoint_stops_migration(old_workspace, monkeypatch) -> None:
    root, db, _, vault, _ = old_workspace

    def fail(*args):
        raise ManagerError("Checkpoint lỗi giả lập.")

    monkeypatch.setattr(backup, "create_backup", fail)
    with pytest.raises(ManagerError, match="lỗi giả lập"):
        Workspace(root, PASSWORD)
    engine = persistence.engine_for(db, vault.db_key)
    try:
        assert persistence.current_revision(engine) == persistence.FOUNDATION_REVISION
    finally:
        engine.dispose()


def test_migration_rolls_back_schema_and_keeps_checkpoint(old_workspace, monkeypatch) -> None:
    root, db, _, vault, _ = old_workspace
    upgrade = persistence._upgrade

    def fail_after_upgrade(connection, revision):
        upgrade(connection, revision)
        raise ManagerError("Migration lỗi giả lập.")

    monkeypatch.setattr(persistence, "_upgrade", fail_after_upgrade)
    with pytest.raises(ManagerError, match="lỗi giả lập"):
        Workspace(root, PASSWORD)
    engine = persistence.engine_for(db, vault.db_key)
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT name FROM sqlite_master WHERE name = 'cases'").first() is None
        assert persistence.current_revision(engine) == persistence.FOUNDATION_REVISION
        assert len(list((root / "vault" / "backups").glob("*.age"))) == 1
    finally:
        engine.dispose()


def test_case_browser_creates_via_dialog_and_opens_details(tmp_path: Path) -> None:
    root = tmp_path / "Giao diện giả lập"
    root.mkdir()
    prepare_workspace(root, PASSWORD, str(x25519.Identity.generate().to_public()))
    app = QApplication.instance() or QApplication([])
    window = MainWindow(app)
    window.show()
    window._submit(lambda: Workspace(root, PASSWORD), lambda value, error: window._opened(root, value, error))

    def wait_until(condition) -> None:
        deadline = monotonic() + 15
        while not condition() and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert condition()

    try:
        wait_until(lambda: window.workspace is not None and not window.busy)
        next(button for button in window.findChildren(QPushButton) if button.text() == "Quản lý hồ sơ").click()
        browser = window.findChild(CaseBrowser)
        wait_until(lambda: not browser.working)
        entered = []

        def fill_form() -> None:
            dialog = app.activeModalWidget()
            if isinstance(dialog, CaseForm):
                dialog.inputs["code"].setText("UI-SYNTH")
                dialog.inputs["title"].setText("Kiểm tra giao diện")
                dialog.type_box.setCurrentIndex(dialog.type_box.findData("verification"))
                dialog.accept()
                entered.append(True)

        QTimer.singleShot(0, fill_form)
        browser.create_button.click()
        wait_until(lambda: not browser.working and browser.model.rowCount() == 1)
        assert entered
        browser.search.setText("kiem tra")
        wait_until(lambda: not browser.debounce.isActive() and not browser.working)
        assert browser.model.rows[0].code == "UI-SYNTH"

        seen = []
        detail_deadline = monotonic() + 14

        def check_detail() -> None:
            dialog = app.activeModalWidget()
            if isinstance(dialog, CaseDetailDialog):
                seen.append(dialog.windowTitle())
                window.request_lock()
            elif monotonic() < detail_deadline:
                QTimer.singleShot(40, check_detail)

        browser.table.selectRow(0)
        QTimer.singleShot(40, check_detail)
        browser.open_button.click()
        wait_until(lambda: seen and window.workspace is None and not window.busy)
        assert "Chi tiết hồ sơ" in seen
    finally:
        window.close()
