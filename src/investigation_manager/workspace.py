import logging
import msvcrt
import os
import secrets
import tempfile
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from pyrage import x25519

from . import authentication, backup, persistence
from .authentication import VaultSecrets
from .calendar_service import CalendarService
from .case_service import CaseService
from .deadline_service import DeadlineService
from .errors import ManagerError
from .files import approved_root, reject_reparse, require_space
from .windows import UserProtector
from .work_service import WorkService


@contextmanager
def _lease(root: Path) -> Iterator[None]:
    marker = root / "workspace.lock"
    reject_reparse(marker)
    if marker.is_dir():
        raise ManagerError("Tên workspace.lock đã được dùng cho một thư mục. Hãy chọn vị trí khác.")
    with marker.open("a+b") as handle:
        if os.fstat(handle.fileno()).st_size:
            raise ManagerError("Tên workspace.lock đã được dùng cho một tệp có nội dung. Hãy chọn vị trí khác.")
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ManagerError("Workspace đang được mở ở một nơi khác.") from None
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _structure(data: Path) -> None:
    for dirname in ("database", "config", "documents", "backups", "exports", "logs"):
        (data / dirname).mkdir()


def _require_available_vault(destination: Path) -> None:
    try:
        destination.lstat()
    except FileNotFoundError:
        return
    raise ManagerError("Vị trí đã có mục tên vault. Hãy mở workspace hiện có hoặc chọn vị trí khác.")


class Workspace:
    def __init__(self, root: Path, password: str) -> None:
        self.root = approved_root(root)
        self.data = self.root / "vault"
        self.db = self.data / "database" / "investigation.db"
        self._lease = _lease(self.root)
        self._lease.__enter__()
        self.engine = None
        self.cases: CaseService | None = None
        self.deadlines: DeadlineService | None = None
        self.work: WorkService | None = None
        self.calendar: CalendarService | None = None
        self.vault = None
        self.log_handler = None
        self.upgrade_checkpoint: tuple[Path, str] | None = None
        try:
            self.vault = authentication.unlock(self.data / "config" / "vault.bin", password, UserProtector())
            self.engine = persistence.engine_for(self.db, self.vault.db_key)
            revision = persistence.current_revision(self.engine)
            if revision != persistence.REVISION:
                self.upgrade_checkpoint = backup.create_backup(self.db, self.data / "backups", self.vault, self.engine)
                persistence.migrate_workspace(self.engine, self.vault.workspace_id, revision)
            self.actor = persistence.verify(self.engine, self.vault.workspace_id)
            self.cases = CaseService(self.engine, self.actor)
            self.deadlines = DeadlineService(self.engine, self.actor)
            self.work = WorkService(self.engine, self.actor, self.data / "exports")
            self.calendar = CalendarService(self.work)
            persistence.record(self.engine, self.actor, "workspace_unlocked")
            log_file = self.data / "logs" / "application.log"
            reject_reparse(log_file)
            for generation in range(1, 4):
                reject_reparse(log_file.with_name(f"{log_file.name}.{generation}"))
            self.log_handler = RotatingFileHandler(log_file, maxBytes=131072, backupCount=3, encoding="utf-8", delay=True)
            self.log_handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        except BaseException:
            self.close()
            raise

    def log(self, code: str) -> None:
        if self.log_handler is not None:
            entry = logging.LogRecord("investigation_manager", logging.INFO, "", 0, code, (), None)
            self.log_handler.handle(entry)

    def save_backup(self) -> tuple[Path, str]:
        assert self.vault is not None and self.engine is not None
        result = backup.create_backup(self.db, self.data / "backups", self.vault, self.engine)
        persistence.record(self.engine, self.actor, "backup_verified")
        self.log("backup_verified")
        return result

    def recovery_key(self, password: str) -> str:
        assert self.vault is not None and self.engine is not None
        unlocked = authentication.unlock(self.data / "config" / "vault.bin", password, UserProtector())
        if unlocked != self.vault:
            raise ManagerError("Thông tin khóa đã thay đổi. Hãy khóa rồi mở lại workspace.")
        persistence.record(self.engine, self.actor, "recovery_key_viewed")
        return unlocked.local_identity

    def backup_status(self) -> str | None:
        assert self.engine is not None
        history = persistence.backup_history
        with self.engine.connect() as connection:
            row = connection.execute(history.select().order_by(history.c.verified_at.desc(), history.c.id.desc()).limit(1)).first()
        if row is None:
            return None
        path = self.data / "backups" / f"backup-{row.id}.age"
        reject_reparse(path)
        return row.verified_at if path.is_file() else None

    def close(self) -> None:
        self.cases = None
        self.deadlines = None
        self.calendar = None
        self.work = None
        try:
            if self.engine is not None:
                self.engine.dispose()
                self.engine = None
            if self.log_handler is not None:
                self.log_handler.close()
                self.log_handler = None
        finally:
            self.vault = None
            self._lease.__exit__(None, None, None)


def prepare_workspace(
    root: Path, password: str, recovery_recipient: str | None = None, *,
    recovery: tuple[Path, str, str] | None = None,
) -> None:
    root = approved_root(root)
    recipient = str(backup.recipient(recovery_recipient)) if recovery_recipient is not None else None
    destination = root / "vault"
    _require_available_vault(destination)
    with _lease(root):
        _require_available_vault(destination)
        if recovery is not None and any(item.name != "workspace.lock" for item in root.iterdir()):
            raise ManagerError("Hãy chọn thư mục trống để phục hồi bản sao lưu.")
        require_space(root, 8 * 1024 * 1024)
        with tempfile.TemporaryDirectory(prefix=".prepare-", dir=root) as temporary:
            staging = Path(temporary) / "vault"
            staging.mkdir()
            _structure(staging)
            db = staging / "database" / "investigation.db"
            key = secrets.token_bytes(32)
            if recovery is None:
                workspace_id = str(uuid4())
                revision = persistence.REVISION
            else:
                source, digest, recovery_key = recovery
                workspace_id, revision = backup.restore_snapshot(source, digest, recovery_key, staging, db, key)
            engine = persistence.engine_for(db, key, create=recovery is None)
            try:
                if recovery is None:
                    persistence.initialize(engine, workspace_id)
                elif revision != persistence.REVISION:
                    persistence.migrate_workspace(engine, workspace_id, revision)
                actor = persistence.verify(engine, workspace_id, full=True)
                if recovery is not None:
                    persistence.record(engine, actor, "workspace_restored")
            finally:
                engine.dispose()
            vault = VaultSecrets(workspace_id, key, str(x25519.Identity.generate()), recipient)
            authentication.configure(staging / "config" / "vault.bin", password, vault, UserProtector())
            try:
                os.rename(staging, destination)
            except OSError:
                _require_available_vault(destination)
                raise
