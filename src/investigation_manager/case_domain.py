from dataclasses import dataclass
from datetime import date, datetime
from unicodedata import combining, normalize

from .errors import ManagerError

STATUSES = {
    "received": "Tiếp nhận",
    "active": "Đang giải quyết",
    "suspended": "Tạm đình chỉ",
    "closed": "Đã kết thúc",
}
TRANSITIONS = {
    "received": ("active",),
    "active": ("suspended", "closed"),
    "suspended": ("active",),
    "closed": ("active",),
}
PRIORITIES = {1: "Thấp", 2: "Bình thường", 3: "Cao"}
REPORT_GROUPS = {"source": "Nguồn tin", "criminal": "Vụ án hình sự", "other": "Khác"}
FIELD_LABELS = {
    "code": "Mã quản lý",
    "filing_number": "Số thụ lý",
    "title": "Tên hồ sơ",
    "type_id": "Loại hồ sơ",
    "received_on": "Ngày tiếp nhận",
    "assigned_on": "Ngày phân công",
    "owner": "Người phụ trách",
    "unit": "Đơn vị phụ trách",
    "priority": "Mức ưu tiên",
    "summary": "Tóm tắt",
    "direction": "Hướng xử lý dự kiến",
    "notes": "Ghi chú",
    "tags": "Thẻ",
}
TEXT_LIMITS = {
    "code": 60, "filing_number": 100, "title": 200, "owner": 120, "unit": 120,
    "summary": 5000, "direction": 5000, "notes": 5000,
}
EVENT_LABELS = {
    "received": "Tiếp nhận hồ sơ",
    "assigned": "Phân công",
    "edited": "Chỉnh sửa hồ sơ",
    "status_changed": "Chuyển trạng thái",
    "resumed": "Phục hồi giải quyết",
    "reopened": "Mở lại hồ sơ",
    "pinned": "Ghim hồ sơ",
    "unpinned": "Bỏ ghim hồ sơ",
    "archived": "Lưu trữ",
    "unarchived": "Khôi phục hiển thị",
}


def identity_key(value: str) -> str:
    return " ".join(normalize("NFKC", value).casefold().split())


def search_key(value: str) -> str:
    normalized = normalize("NFKD", value.casefold().replace("đ", "d"))
    return " ".join("".join(letter for letter in normalized if not combining(letter)).split())


def clean_text(value: str, label: str, limit: int, *, required: bool = False) -> str:
    value = normalize("NFC", value.strip())
    if (required and not value) or len(value) > limit or "\x00" in value:
        raise ManagerError(f"{label} phải có {'1' if required else 'tối đa'} {'đến ' if required else ''}{limit} ký tự.")
    return value


@dataclass(frozen=True)
class CaseDraft:
    code: str
    title: str
    type_id: str
    received_on: date
    filing_number: str = ""
    assigned_on: date | None = None
    owner: str = ""
    unit: str = ""
    priority: int = 2
    summary: str = ""
    direction: str = ""
    notes: str = ""
    tags: tuple[str, ...] = ()

    def clean(self) -> "CaseDraft":
        values = {
            field: clean_text(getattr(self, field), FIELD_LABELS[field], limit, required=field in ("code", "title"))
            for field, limit in TEXT_LIMITS.items()
        }
        if type(self.received_on) is not date or self.received_on.year < 1900:
            raise ManagerError("Ngày tiếp nhận không hợp lệ.")
        if self.assigned_on is not None and (
            type(self.assigned_on) is not date or self.assigned_on < self.received_on
        ):
            raise ManagerError("Ngày phân công phải từ ngày tiếp nhận trở đi.")
        if self.priority not in PRIORITIES:
            raise ManagerError("Mức ưu tiên không hợp lệ.")
        if len(self.tags) > 20:
            raise ManagerError("Một hồ sơ có tối đa 20 thẻ.")
        tags = {}
        for tag in self.tags:
            name = clean_text(tag, "Tên thẻ", 50)
            if name:
                tags.setdefault(identity_key(name), name)
        return CaseDraft(
            **values, type_id=self.type_id, received_on=self.received_on,
            assigned_on=self.assigned_on, priority=self.priority, tags=tuple(tags.values()),
        )


@dataclass(frozen=True)
class CaseType:
    id: str
    name: str
    report_group: str
    enabled: bool


@dataclass(frozen=True)
class CaseSummary:
    id: str
    code: str
    title: str
    type_name: str
    filing_number: str
    status: str
    priority: int
    received_on: date
    updated_at: str
    pinned: bool


@dataclass(frozen=True)
class CaseDetail:
    id: str
    draft: CaseDraft
    type_name: str
    status: str
    pinned: bool
    archived_at: str | None
    closed_on: date | None
    updated_at: str
    row_version: int


@dataclass(frozen=True)
class CaseEvent:
    id: int
    kind: str
    occurred_on: date
    recorded_at: str
    detail: str


@dataclass(frozen=True)
class CaseFilters:
    query: str = ""
    type_id: str | None = None
    status: str | None = None
    priority: int | None = None
    visibility: str = "open"
    sort: str = "priority"


CaseCursor = tuple[bool | int | str | date, ...]


@dataclass(frozen=True)
class CasePage:
    rows: tuple[CaseSummary, ...]
    next_cursor: CaseCursor | None


def display_value(value: object) -> str:
    if value is None or value == "" or value == ():
        return "—"
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, tuple):
        return ", ".join(value)
    return str(value)


def display_time(value: str) -> str:
    return datetime.fromisoformat(value).astimezone().strftime("%d/%m/%Y %H:%M")
