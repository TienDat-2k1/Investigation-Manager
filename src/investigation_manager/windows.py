import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from .errors import ManagerError


class DataBlob(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, *, protect: bool, context: bytes) -> bytes:
    if os.name != "nt":
        raise ManagerError("Kho dữ liệu này yêu cầu Windows.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    function.argtypes = [
        ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.POINTER(DataBlob),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob),
    ]
    function.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    source_buffer = ctypes.create_string_buffer(data)
    context_buffer = ctypes.create_string_buffer(context)
    source = DataBlob(len(data), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_char)))
    entropy = DataBlob(len(context), ctypes.cast(context_buffer, ctypes.POINTER(ctypes.c_char)))
    output = DataBlob()
    try:
        if not function(ctypes.byref(source), None, ctypes.byref(entropy), None, None, 1, ctypes.byref(output)):
            raise ManagerError("Windows không mở được thông tin bảo vệ của workspace.")
        return ctypes.string_at(output.data, output.length)
    finally:
        ctypes.memset(source_buffer, 0, len(data))
        if output.data:
            ctypes.memset(output.data, 0, output.length)
            kernel32.LocalFree(output.data)


class UserProtector:
    _context = b"Investigation Manager / bootstrap / v1"

    def protect(self, data: bytes) -> bytes:
        return _dpapi(data, protect=True, context=self._context)

    def unprotect(self, data: bytes) -> bytes:
        return _dpapi(data, protect=False, context=self._context)


def _drive_type(path: Path) -> int:
    if os.name != "nt":
        raise ManagerError("Workspace yêu cầu ổ NTFS cục bộ trên Windows.")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetDriveTypeW.restype = wintypes.UINT
    return kernel32.GetDriveTypeW(path.anchor) if len(path.anchor) == 3 else 0


def require_local_backup(path: Path) -> None:
    if _drive_type(path) not in (2, 3):
        raise ManagerError("Hãy chọn bản sao lưu trên ổ đĩa cục bộ.")


def require_local_ntfs(path: Path) -> None:
    if _drive_type(path) != 3:
        raise ManagerError("Hãy chọn ổ đĩa cố định cục bộ.")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    filesystem = ctypes.create_unicode_buffer(32)
    info = kernel32.GetVolumeInformationW
    info.argtypes = [
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD,
    ]
    info.restype = wintypes.BOOL
    if not info(path.anchor, None, 0, None, None, None, filesystem, len(filesystem)) or filesystem.value != "NTFS":
        raise ManagerError("Workspace yêu cầu ổ NTFS cục bộ.")
