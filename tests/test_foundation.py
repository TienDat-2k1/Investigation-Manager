import hashlib
import sqlite3
from time import monotonic, sleep
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QLabel, QPushButton
from pyrage import x25519

from investigation_manager import authentication, backup, persistence
from investigation_manager.errors import ManagerError
from investigation_manager.presentation import AccessDialog, MainWindow
from investigation_manager.windows import UserProtector
from investigation_manager.workspace import Workspace, prepare_workspace

PASSWORD = "synthetic-password-A"
RESTORE_PASSWORD = "synthetic-password-B"


@pytest.fixture
def prepared(tmp_path: Path):
    root = tmp_path / "Hồ sơ giả lập"
    root.mkdir()
    key = x25519.Identity.generate()
    prepare_workspace(root, PASSWORD, str(key.to_public()))
    return root, key


def test_dpapi_user_round_trip() -> None:
    protector = UserProtector()
    payload = "giá trị giả lập".encode()
    ciphertext = protector.protect(payload)
    assert ciphertext != payload
    assert protector.unprotect(ciphertext) == payload


def test_encrypted_database_schema_and_lease(prepared) -> None:
    root, _ = prepared
    workspace = Workspace(root, PASSWORD)
    try:
        assert workspace.db.read_bytes()[:16] != b"SQLite format 3\x00"
        with sqlite3.connect(f"{workspace.db.as_uri()}?mode=ro", uri=True) as plaintext:
            with pytest.raises(sqlite3.DatabaseError):
                plaintext.execute("SELECT * FROM sqlite_master").fetchall()
        with pytest.raises(persistence.dbapi2.DatabaseError):
            persistence.raw_connection(workspace.db, bytes(32))
        with workspace.engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == persistence.REVISION
        with pytest.raises(ManagerError, match="được mở"):
            Workspace(root, PASSWORD)
    finally:
        workspace.close()


def test_login_delay_survives_reopen_and_detects_clock_rollback(prepared, monkeypatch) -> None:
    root, _ = prepared
    clock = [1000.0]
    monkeypatch.setattr(authentication.time, "time", lambda: clock[0])
    for _ in range(3):
        with pytest.raises(ManagerError, match="không đúng"):
            Workspace(root, "wrong-synthetic-password")
    with pytest.raises(ManagerError, match="giới hạn"):
        Workspace(root, PASSWORD)
    clock[0] = 999
    with pytest.raises(ManagerError, match="đã lùi"):
        Workspace(root, PASSWORD)
    clock[0] = 1002
    Workspace(root, PASSWORD).close()


def test_verified_backup_and_recovery_rekeys(prepared, tmp_path: Path) -> None:
    root, recovery_id = prepared
    workspace = Workspace(root, PASSWORD)
    try:
        old_key = workspace.vault.db_key
        actor = workspace.actor
        archive, digest = workspace.save_backup()
        assert workspace.backup_status() is not None
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    finally:
        workspace.close()
    target = tmp_path / "phục hồi"
    target.mkdir()
    public = str(recovery_id.to_public())
    prepare_workspace(target, RESTORE_PASSWORD, public, recovery=(archive, digest, str(recovery_id)))
    restored = Workspace(target, RESTORE_PASSWORD)
    try:
        assert restored.actor == actor
        assert restored.vault.db_key != old_key
        with restored.engine.connect() as connection:
            assert "workspace_restored" in connection.execute(
                persistence.audit_logs.select().with_only_columns(persistence.audit_logs.c.action)
            ).scalars().all()
    finally:
        restored.close()


def test_tampered_backup_and_wrong_key_leave_destination_inactive(prepared, tmp_path: Path) -> None:
    root, recovery_id = prepared
    workspace = Workspace(root, PASSWORD)
    try:
        archive, digest = workspace.save_backup()
    finally:
        workspace.close()
    target = tmp_path / "recover"
    target.mkdir()
    public = str(recovery_id.to_public())
    with pytest.raises(ManagerError, match="giải mã"):
        prepare_workspace(
            target, RESTORE_PASSWORD, public,
            recovery=(archive, digest, str(x25519.Identity.generate())),
        )
    payload = archive.read_bytes()
    archive.write_bytes(payload[:-1] + bytes([payload[-1] ^ 1]))
    with pytest.raises(ManagerError, match="không khớp"):
        prepare_workspace(target, RESTORE_PASSWORD, public, recovery=(archive, digest, str(recovery_id)))
    modified_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    with pytest.raises(ManagerError, match="giải mã"):
        prepare_workspace(target, RESTORE_PASSWORD, public, recovery=(archive, modified_digest, str(recovery_id)))
    assert not (target / "vault").exists()


def test_existing_data_is_preserved(tmp_path: Path) -> None:
    marker = tmp_path / "synthetic-existing.txt"
    marker.write_text("keep", encoding="utf-8")
    subfolder = tmp_path / "existing"
    subfolder.mkdir()
    (subfolder / "nested.txt").write_text("also keep", encoding="utf-8")
    recipient = str(x25519.Identity.generate().to_public())
    prepare_workspace(tmp_path, PASSWORD, recipient)
    Workspace(tmp_path, PASSWORD).close()
    with pytest.raises(ManagerError, match="đã có mục tên vault"):
        prepare_workspace(tmp_path, PASSWORD, recipient)
    assert marker.read_text(encoding="utf-8") == "keep"
    assert (subfolder / "nested.txt").read_text(encoding="utf-8") == "also keep"


def test_setup_leaves_conflicting_files_in_place(tmp_path: Path) -> None:
    recipient = str(x25519.Identity.generate().to_public())
    vault = tmp_path / "vault"
    vault.write_bytes(b"unrelated file")
    with pytest.raises(ManagerError, match="đã có mục tên vault"):
        prepare_workspace(tmp_path, PASSWORD, recipient)
    assert vault.read_bytes() == b"unrelated file"
    assert not (tmp_path / "workspace.lock").exists()

    other = tmp_path / "other"
    other.mkdir()
    marker = other / "workspace.lock"
    marker.write_bytes(b"unrelated lock")
    with pytest.raises(ManagerError, match="workspace.lock"):
        prepare_workspace(other, PASSWORD, recipient)
    assert marker.read_bytes() == b"unrelated lock"
    assert not (other / "vault").exists()


def test_workspace_setup_accepts_directory_and_password_without_recovery_key(tmp_path: Path) -> None:
    with pytest.raises(ManagerError, match="khóa age X25519.*age1"):
        backup.recipient("synthetic-invalid-key")
    with pytest.raises(ManagerError, match="Khóa riêng.*không hợp lệ"):
        backup.identity("synthetic-invalid-key")
    with pytest.raises(ManagerError, match="Thư mục workspace chưa tồn tại"):
        prepare_workspace(tmp_path / "missing", PASSWORD)

    app = QApplication.instance() or QApplication([])
    dialog = AccessDialog("create", tmp_path, None)
    try:
        dialog.password.setText(PASSWORD)
        dialog.confirmation.setText(PASSWORD)
        dialog.validate()
        assert dialog.result() == AccessDialog.DialogCode.Rejected
        assert "bảo vệ" in dialog.error.text()
        assert dialog.password.text() == PASSWORD
        dialog.approved.setChecked(True)
        dialog.validate()
        assert dialog.result() == AccessDialog.DialogCode.Accepted
        _, open_created = dialog.operation()
        workspace = open_created()
        try:
            assert workspace.vault.recovery_recipient is None
        finally:
            workspace.close()
    finally:
        dialog.deleteLater()
        QCoreApplication.sendPostedEvents(dialog, QEvent.Type.DeferredDelete)


def test_generated_recovery_key_requires_password_and_restores_backup(tmp_path: Path) -> None:
    root, target = tmp_path / "workspace", tmp_path / "restored"
    root.mkdir()
    target.mkdir()
    prepare_workspace(root, PASSWORD)
    workspace = Workspace(root, PASSWORD)
    try:
        with pytest.raises(ManagerError, match="Mật khẩu không đúng"):
            workspace.recovery_key("wrong-synthetic-password")
        key = workspace.recovery_key(PASSWORD)
        archive, digest = workspace.save_backup()
    finally:
        workspace.close()
    prepare_workspace(target, RESTORE_PASSWORD, recovery=(archive, digest, key))
    restored = Workspace(target, RESTORE_PASSWORD)
    try:
        assert restored.recovery_key(RESTORE_PASSWORD) != key
    finally:
        restored.close()


def test_unsupported_revision_and_missing_database_fail_closed(prepared) -> None:
    root, _ = prepared
    workspace = Workspace(root, PASSWORD)
    path = workspace.db
    try:
        with workspace.engine.begin() as connection:
            connection.exec_driver_sql("UPDATE alembic_version SET version_num = 'future_revision'")
    finally:
        workspace.close()
    with pytest.raises(ManagerError, match="không tương thích"):
        Workspace(root, PASSWORD)
    path.rename(path.with_suffix(".saved"))
    with pytest.raises(persistence.dbapi2.DatabaseError):
        persistence.raw_connection(path, bytes(32))
    assert not path.exists()


def test_window_opens_and_locks_after_idle(prepared) -> None:
    root, _ = prepared
    app = QApplication.instance() or QApplication([])
    window = MainWindow(app)
    window.show()
    window._submit(lambda: Workspace(root, PASSWORD), lambda value, error: window._opened(root, value, error))

    def wait_for_worker() -> None:
        deadline = monotonic() + 15
        while window.busy and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert not window.busy, "Workspace worker did not finish"

    try:
        wait_for_worker()
        assert window.workspace is not None, [label.text() for label in window.findChildren(QLabel)]
        window.shell.buttons["security"].click()
        assert "Tạo bản sao lưu" in {button.text() for button in window.page_widget.findChildren(QPushButton)}
        window.last_activity -= 301
        window._check_idle()
        wait_for_worker()
        assert window.workspace is None
        assert "Mở workspace…" in {button.text() for button in window.findChildren(QPushButton)}
    finally:
        window.close()
