import hashlib
import hmac
import io
import json
import secrets
import tempfile
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZIP_STORED, BadZipFile, ZipFile

import pyrage
from pyrage import x25519
from sqlalchemy.engine import Engine

from .authentication import VaultSecrets, decode, encode
from .errors import ManagerError
from .files import atomic_output, read_limited, reject_reparse, require_space
from .persistence import SUPPORTED_REVISIONS, backup_history, current_revision, engine_for, export_snapshot, utc_now, verify
from .windows import require_local_backup

DB_LIMIT = 64 * 1024 * 1024
ARCHIVE_LIMIT = DB_LIMIT + 256 * 1024


def recipient(value: str):
    try:
        return x25519.Recipient.from_str(value.strip())
    except (pyrage.RecipientError, ValueError):
        raise ManagerError("Khóa công khai phục hồi không hợp lệ. Hãy dán đầy đủ khóa age X25519 bắt đầu bằng age1.") from None


def identity(value: str):
    try:
        return x25519.Identity.from_str(value.strip())
    except (pyrage.IdentityError, ValueError):
        raise ManagerError("Khóa riêng phục hồi age không hợp lệ.") from None


def _encode_archive(manifest: dict, snapshot: bytes) -> bytes:
    stream = io.BytesIO()
    with ZipFile(stream, "w", ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest).encode("ascii"))
        archive.writestr("snapshot.db", snapshot)
    return stream.getvalue()


def _decode_archive(payload: bytes) -> tuple[dict, bytes]:
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            entries = archive.infolist()
            if len(entries) != 2 or {entry.filename for entry in entries} != {"manifest.json", "snapshot.db"}:
                raise ValueError
            for name, limit in (("manifest.json", 8192), ("snapshot.db", DB_LIMIT)):
                entry = archive.getinfo(name)
                if entry.file_size > limit or entry.compress_type != ZIP_STORED:
                    raise ValueError
            manifest = json.loads(archive.read("manifest.json"))
            snapshot = archive.read("snapshot.db")
        if manifest["format"] != 1 or manifest["schema"] not in SUPPORTED_REVISIONS:
            raise ManagerError("Phiên bản bản sao lưu không tương thích.")
        for field in ("workspace_id", "backup_id"):
            if str(UUID(manifest[field])) != manifest[field]:
                raise ValueError
        if len(decode(manifest["snapshot_key"])) != 32 or not hmac.compare_digest(
            hashlib.sha256(snapshot).hexdigest(), manifest["snapshot_sha256"]
        ):
            raise ValueError
        return manifest, snapshot
    except (BadZipFile, KeyError, TypeError, ValueError, RuntimeError, AttributeError):
        raise ManagerError("Bản sao lưu có nội dung không hợp lệ.") from None


def _decrypt(payload: bytes, backup_identity) -> tuple[dict, bytes]:
    try:
        decrypted = pyrage.decrypt(payload, [backup_identity])
    except pyrage.DecryptError:
        raise ManagerError("Không giải mã được bản sao lưu bằng khóa này.") from None
    return _decode_archive(decrypted)


def create_backup(db: Path, folder: Path, vault: VaultSecrets, engine: Engine) -> tuple[Path, str]:
    reject_reparse(folder)
    revision = current_revision(engine)
    if db.stat().st_size > DB_LIMIT:
        raise ManagerError("Bản Phase 1 hỗ trợ cơ sở dữ liệu tối đa 64 MiB khi sao lưu.")
    require_space(folder, 3 * db.stat().st_size + 2 * 1024 * 1024)
    backup_id = str(uuid4())
    local_identity = identity(vault.local_identity)
    recipients = [local_identity.to_public()]
    if vault.recovery_recipient is not None:
        recipients.append(recipient(vault.recovery_recipient))
    snapshot_key = secrets.token_bytes(32)
    with tempfile.TemporaryDirectory(prefix=".snapshot-", dir=folder) as temporary:
        snapshot_path = Path(temporary) / "snapshot.db"
        export_snapshot(db, vault.db_key, snapshot_path, snapshot_key)
        snapshot = read_limited(snapshot_path, DB_LIMIT)
        manifest = {
            "format": 1, "schema": revision, "workspace_id": vault.workspace_id,
            "backup_id": backup_id, "created_at": utc_now(), "snapshot_key": encode(snapshot_key),
            "snapshot_sha256": hashlib.sha256(snapshot).hexdigest(),
        }
        envelope = pyrage.encrypt(_encode_archive(manifest, snapshot), recipients)
        destination = folder / f"backup-{backup_id}.age"
        with atomic_output(destination) as output:
            output.write(envelope)
            output.flush()
            output.seek(0)
            readback = output.read(ARCHIVE_LIMIT + 1)
            if len(readback) > ARCHIVE_LIMIT or readback != envelope:
                raise ManagerError("Bản sao lưu ghi ra đĩa không khớp.")
            checked_manifest, checked_snapshot = _decrypt(readback, local_identity)
            if checked_manifest != manifest:
                raise ManagerError("Thông tin bản sao lưu không khớp.")
            snapshot_path.write_bytes(checked_snapshot)
            check_engine = engine_for(snapshot_path, snapshot_key)
            try:
                verify(check_engine, vault.workspace_id, full=True, revision=revision)
            finally:
                check_engine.dispose()
            digest = hashlib.sha256(readback).hexdigest()
    with engine.begin() as connection:
        connection.execute(backup_history.insert().values(id=backup_id, verified_at=utc_now(), sha256=digest))
    return destination, digest


def restore_snapshot(
    source: Path, digest: str, external_identity: str, staging: Path, destination: Path, new_key: bytes,
) -> tuple[str, str]:
    if len(digest.strip()) != 64:
        raise ManagerError("Cần mã SHA-256 từ danh mục bản sao lưu tin cậy.")
    require_local_backup(source)
    payload = read_limited(source, ARCHIVE_LIMIT)
    if not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), digest.strip().lower()):
        raise ManagerError("Mã SHA-256 của bản sao lưu không khớp.")
    manifest, snapshot = _decrypt(payload, identity(external_identity))
    require_space(staging.parent, 3 * len(snapshot) + 2 * 1024 * 1024)
    with tempfile.TemporaryDirectory(prefix=".restore-", dir=staging.parent) as temporary:
        original = Path(temporary) / "snapshot.db"
        original.write_bytes(snapshot)
        export_snapshot(original, decode(manifest["snapshot_key"]), destination, new_key)
    return manifest["workspace_id"], manifest["schema"]
