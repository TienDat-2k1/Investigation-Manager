from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Iterator

from .deadline_domain import WORKSPACE_TZ
from .errors import ManagerError

TASK_STATES = {
    "new": "Chưa thực hiện", "active": "Đang thực hiện", "waiting": "Đang chờ",
    "paused": "Tạm hoãn", "done": "Hoàn thành", "cancelled": "Hủy bỏ",
}
RESULT_STATES = {"waiting": "Đang chờ", "received": "Đã nhận", "cancelled": "Đã hủy"}
REPEATS = {"none": "Một lần", "daily": "Hằng ngày", "weekly": "Hằng tuần", "monthly": "Hằng tháng"}
SOURCES = {
    "personal": "Lịch riêng", "deadline": "Thời hạn", "task": "Công việc",
    "required": "Hạn trả kết quả", "expected": "Dự kiến nhận", "follow": "Đôn đốc",
}
WORK_EVENTS = {
    "task_created": "Tạo công việc", "task_edited": "Sửa công việc",
    "task_status": "Chuyển trạng thái công việc", "task_checklist": "Cập nhật checklist",
    "result_sent": "Gửi yêu cầu", "result_edited": "Sửa thông tin chờ kết quả",
    "result_followed": "Đôn đốc kết quả", "result_received": "Nhận kết quả",
    "result_cancelled": "Hủy theo dõi kết quả", "manual_document": "Ban hành văn bản",
    "manual_note": "Ghi chú nghiệp vụ", "correction": "Đính chính",
}


def today() -> date:
    return datetime.now(WORKSPACE_TZ).date()


def iso(day: date | None) -> str | None:
    return day.isoformat() if day is not None else None


def clock(value: str) -> str:
    try:
        return datetime.strptime(value.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        raise ManagerError("Hãy nhập giờ theo định dạng HH:mm.") from None


def period(anchor: date, mode: str) -> tuple[date, date]:
    if mode == "day":
        return anchor, anchor
    if mode == "week":
        monday = anchor - timedelta(days=anchor.weekday())
        return monday, monday + timedelta(days=6)
    if mode == "month":
        return anchor.replace(day=1), anchor.replace(day=monthrange(anchor.year, anchor.month)[1])
    if mode == "agenda":
        return anchor, anchor + timedelta(days=29)
    raise ManagerError("Chế độ lịch không hợp lệ.")


def occurrence(day: date, origin: date, repeat: str, until: date | None) -> bool:
    if day < origin or (until is not None and day > until):
        return False
    if repeat == "none":
        return day == origin
    if repeat == "weekly":
        return (day - origin).days % 7 == 0
    if repeat == "monthly":
        return day.day == min(origin.day, monthrange(day.year, day.month)[1])
    return repeat == "daily"


def days(since: date, until: date) -> Iterator[date]:
    for offset in range((until - since).days + 1):
        yield since + timedelta(days=offset)
