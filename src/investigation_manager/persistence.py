from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Column, MetaData, String, Table, create_engine, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import NullPool
from sqlcipher3 import dbapi2

from .errors import ManagerError
from .files import reject_reparse

FOUNDATION_REVISION = "0001_foundation"
CASE_REVISION = "0002_case_management"
DEADLINE_REVISION = "0003_deadline_management"
REVISION = "0004_work_management"
SUPPORTED_REVISIONS = (FOUNDATION_REVISION, CASE_REVISION, DEADLINE_REVISION, REVISION)
metadata = MetaData()
users = Table("users", metadata, Column("id", String, primary_key=True), Column("role", String, nullable=False))
settings = Table("settings", metadata, Column("key", String, primary_key=True), Column("value", String, nullable=False))
audit_logs = Table(
    "audit_logs", metadata,
    Column("id", String, primary_key=True),
    Column("actor_id", String, nullable=False),
    Column("action", String, nullable=False),
    Column("occurred_at", String, nullable=False),
)
backup_history = Table(
    "backup_history", metadata,
    Column("id", String, primary_key=True),
    Column("verified_at", String, nullable=False),
    Column("sha256", String(64), nullable=False),
)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def raw_connection(path: Path, key: bytes, *, create: bool = False, readonly: bool = False):
    if len(key) != 32:
        raise ManagerError("Khóa cơ sở dữ liệu không hợp lệ.")
    for candidate in (path, path.with_name(path.name + "-journal"), path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm")):
        reject_reparse(candidate)
    mode = "ro" if readonly else "rwc" if create else "rw"
    connection = dbapi2.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=5)
    try:
        if not connection.execute("PRAGMA cipher_version").fetchone():
            raise ManagerError("Thiếu trình điều khiển SQLCipher.")
        connection.execute("PRAGMA cipher_log_level = NONE").fetchone()
        connection.execute(f"""PRAGMA key = "x'{key.hex()}'" """)
        if connection.execute("PRAGMA cipher_status").fetchone() not in ((1,), ("1",)):
            raise ManagerError("Không xác nhận được mã hóa SQLCipher.")
        connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA temp_store = MEMORY")
        return connection
    except BaseException:
        connection.close()
        raise


def engine_for(path: Path, key: bytes, *, create: bool = False) -> Engine:
    return create_engine(
        "sqlite://",
        module=dbapi2,
        creator=lambda: raw_connection(path, key, create=create),
        poolclass=NullPool,
        hide_parameters=True,
    )


def _upgrade(connection: Connection, revision: str) -> None:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations").replace("%", "%%"))
    config.attributes["connection"] = connection
    command.upgrade(config, revision)


def initialize(engine: Engine, workspace_id: str, *, revision: str = REVISION) -> str:
    actor = str(uuid4())
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        if MigrationContext.configure(connection).get_current_revision() is not None:
            raise ManagerError("Cơ sở dữ liệu nguồn đã có phiên bản.")
        _upgrade(connection, revision)
        connection.execute(users.insert().values(id=actor, role="operator"))
        connection.execute(settings.insert().values(key="workspace_id", value=workspace_id))
        append_audit(connection, actor, "workspace_created")
    return actor


def current_revision(engine: Engine) -> str:
    with engine.connect() as connection:
        revision = MigrationContext.configure(connection).get_current_revision()
    if revision not in SUPPORTED_REVISIONS:
        raise ManagerError("Phiên bản cơ sở dữ liệu không tương thích với bản ứng dụng này.")
    return revision


def _verify(connection: Connection, workspace_id: str, revision: str, *, full: bool) -> str:
    if MigrationContext.configure(connection).get_current_revision() != revision:
        raise ManagerError("Phiên bản cơ sở dữ liệu không tương thích với bản ứng dụng này.")
    workspace = connection.execute(select(settings.c.value).where(settings.c.key == "workspace_id")).scalar_one()
    if workspace != workspace_id:
        raise ManagerError("Cơ sở dữ liệu không khớp workspace.")
    if full:
        checks = connection.exec_driver_sql("PRAGMA integrity_check").scalars().all()
        if checks != ["ok"] or connection.exec_driver_sql("PRAGMA foreign_key_check").first():
            raise ManagerError("Kiểm tra toàn vẹn cơ sở dữ liệu thất bại.")
        if connection.exec_driver_sql("PRAGMA cipher_integrity_check").first():
            raise ManagerError("Kiểm tra mã hóa cơ sở dữ liệu thất bại.")
    return connection.execute(select(users.c.id).where(users.c.role == "operator")).scalar_one()


def verify(engine: Engine, workspace_id: str, *, full: bool = False, revision: str = REVISION) -> str:
    with engine.connect() as connection:
        return _verify(connection, workspace_id, revision, full=full)


def migrate_workspace(engine: Engine, workspace_id: str, source: str) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        actor = _verify(connection, workspace_id, source, full=True)
        _upgrade(connection, REVISION)
        _verify(connection, workspace_id, REVISION, full=True)
        append_audit(connection, actor, "workspace_migrated_0004")


def append_audit(connection: Connection, actor: str, action: str) -> None:
    connection.execute(audit_logs.insert().values(
        id=str(uuid4()), actor_id=actor, action=action, occurred_at=utc_now()
    ))


def record(engine: Engine, actor: str, action: str) -> None:
    with engine.begin() as connection:
        append_audit(connection, actor, action)


def export_snapshot(
    source: Path, source_key: bytes, destination: Path, destination_key: bytes
) -> None:
    if destination.exists():
        raise ManagerError("Tệp đích đã tồn tại.")
    connection = raw_connection(source, source_key)
    try:
        connection.execute(
            "ATTACH DATABASE ? AS backup KEY ?",
            (str(destination), f"x'{destination_key.hex()}'"),
        )
        if connection.execute("PRAGMA backup.cipher_status").fetchone() not in ((1,), ("1",)):
            raise ManagerError("Không xác nhận được mã hóa của bản sao cơ sở dữ liệu.")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("SELECT sqlcipher_export('backup')").fetchone()
        connection.commit()
        connection.execute("DETACH DATABASE backup")
    finally:
        connection.close()
