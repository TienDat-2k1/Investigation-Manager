import os
import shutil
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator

from .errors import ManagerError
from .windows import require_local_ntfs


def reject_reparse(path: Path) -> None:
    if not path.is_absolute() or any(part == ".." or ":" in part for part in path.parts[1:]):
        raise ManagerError("Đường dẫn phải tuyệt đối và không dùng luồng tệp thay thế.")
    for item in (*reversed(path.parents), path):
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ManagerError("Không dùng đường dẫn chuyển hướng hoặc liên kết.")
        if stat.S_ISREG(info.st_mode) and info.st_nlink > 1:
            raise ManagerError("Không dùng tệp có nhiều liên kết cứng.")


def approved_root(path: Path) -> Path:
    require_local_ntfs(path)
    reject_reparse(path)
    try:
        root = path.resolve(strict=True)
    except FileNotFoundError:
        raise ManagerError("Thư mục workspace chưa tồn tại. Hãy tạo thư mục rồi chọn lại.") from None
    program = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    if root.is_relative_to(program) or program.is_relative_to(root):
        raise ManagerError("Workspace phải tách khỏi thư mục chương trình.")
    for name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        location = os.environ.get(name)
        if location and root.is_relative_to(Path(location).resolve()):
            raise ManagerError("Không chọn workspace trong thư mục đồng bộ.")
    if not root.is_dir():
        raise ManagerError("Hãy chọn một thư mục workspace.")
    return root


def require_space(path: Path, minimum: int) -> None:
    if shutil.disk_usage(path).free < minimum:
        raise ManagerError("Dung lượng trống không đủ cho thao tác.")


@contextmanager
def atomic_output(path: Path) -> Iterator[BinaryIO]:
    reject_reparse(path)
    handle = tempfile.NamedTemporaryFile("w+b", suffix=".partial", dir=path.parent, delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def read_limited(path: Path, limit: int) -> bytes:
    reject_reparse(path)
    with path.open("rb") as source:
        payload = source.read(limit + 1)
    if len(payload) > limit:
        raise ManagerError("Dữ liệu vượt giới hạn kích thước của phiên bản này.")
    return payload
