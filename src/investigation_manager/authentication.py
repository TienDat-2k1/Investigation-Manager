import base64
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, VerifyMismatchError
from argon2.low_level import hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .errors import ManagerError
from .files import atomic_output, read_limited
from .windows import UserProtector

PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
MAX_BOOTSTRAP_BYTES = 65536


def encode(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def decode(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


@dataclass(frozen=True)
class VaultSecrets:
    workspace_id: str
    db_key: bytes
    local_identity: str
    recovery_recipient: str | None = None


def _derive_key(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(password.encode("utf-8"), salt, 3, 65536, 2, 32, Type.ID)


def _aad(workspace_id: str) -> bytes:
    return f"Investigation Manager / vault / v1 / {workspace_id}".encode("ascii")


def _save(path: Path, record: dict, protector: UserProtector) -> None:
    with atomic_output(path) as output:
        output.write(protector.protect(json.dumps(record).encode("ascii")))


def configure(path: Path, password: str, vault: VaultSecrets, protector: UserProtector) -> None:
    if not 12 <= len(password) <= 256:
        raise ManagerError("Mật khẩu phải có từ 12 đến 256 ký tự.")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    payload = json.dumps({
        "db_key": encode(vault.db_key),
        "local_identity": vault.local_identity,
        "recovery_recipient": vault.recovery_recipient,
    }).encode("ascii")
    ciphertext = AESGCM(_derive_key(password, salt)).encrypt(nonce, payload, _aad(vault.workspace_id))
    _save(path, {
        "version": 1,
        "workspace_id": vault.workspace_id,
        "verifier": PASSWORD_HASHER.hash(password),
        "salt": encode(salt),
        "nonce": encode(nonce),
        "ciphertext": encode(ciphertext),
        "failures": 0,
        "retry_at": 0,
        "last_failure": 0,
    }, protector)


def unlock(path: Path, password: str, protector: UserProtector) -> VaultSecrets:
    try:
        data = json.loads(protector.unprotect(read_limited(path, MAX_BOOTSTRAP_BYTES)))
        if data["version"] != 1:
            raise ManagerError("Phiên bản cấu hình khóa không tương thích.")
        now = time.time()
        if now < data["last_failure"]:
            raise ManagerError("Đồng hồ hệ thống đã lùi. Hãy kiểm tra giờ Windows.")
        if now < data["retry_at"]:
            raise ManagerError("Đăng nhập đang bị giới hạn. Hãy chờ trước khi thử lại.")
        try:
            if len(password) > 256:
                raise VerifyMismatchError
            PASSWORD_HASHER.verify(data["verifier"], password)
        except VerifyMismatchError:
            failures = min(data["failures"] + 1, 12)
            now = time.time()
            data.update(
                failures=failures, last_failure=now,
                retry_at=now + (min(2 ** (failures - 3), 300) if failures >= 3 else 0),
            )
            _save(path, data, protector)
            raise ManagerError("Mật khẩu không đúng.") from None

        workspace_id = data["workspace_id"]
        payload = AESGCM(_derive_key(password, decode(data["salt"]))).decrypt(
            decode(data["nonce"]), decode(data["ciphertext"]), _aad(workspace_id),
        )
        vault = json.loads(payload)
        if data["failures"]:
            data.update(failures=0, retry_at=0, last_failure=0)
            _save(path, data, protector)
        return VaultSecrets(workspace_id, decode(vault["db_key"]), vault["local_identity"], vault["recovery_recipient"])
    except (VerificationError, InvalidTag, ValueError, KeyError, TypeError, OSError):
        raise ManagerError("Không đọc được cấu hình bảo vệ của workspace.") from None
