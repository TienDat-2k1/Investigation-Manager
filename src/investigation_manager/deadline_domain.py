from calendar import monthrange
from datetime import UTC, date, datetime, timedelta, timezone

from .errors import ManagerError

WORKSPACE_TZ = timezone(timedelta(hours=7), "UTC+07")
CATEGORIES = {"legal": "Pháp lý", "internal": "Nội bộ", "reminder": "Nhắc việc"}
UNITS = {"hours": "Giờ", "days": "Ngày lịch", "months": "Tháng", "years": "Năm"}
DEFAULT_OFFSETS = (43200, 21600, 10080, 4320, 1440)
MAX_OFFSET = 525600
STATES = {"open": "Đang theo dõi", "completed": "Hoàn thành", "cancelled": "Đã hủy"}


def instant(value: datetime) -> int:
    if value.utcoffset() is None:
        raise ManagerError("Thời điểm cần có múi giờ.")
    return int(value.timestamp())


def now_stamp() -> int:
    return instant(datetime.now(UTC))


def parse_time(value: str) -> datetime:
    try:
        return datetime.strptime(value.strip(), "%d/%m/%Y %H:%M").replace(tzinfo=WORKSPACE_TZ)
    except ValueError:
        raise ManagerError("Hãy nhập ngày và giờ theo định dạng dd/mm/yyyy HH:mm (UTC+07).") from None


def show_time(value: int | None) -> str:
    if value is None:
        return "—"
    return datetime.fromtimestamp(value, WORKSPACE_TZ).strftime("%d/%m/%Y %H:%M")


def calendar_date(value: int) -> date:
    return datetime.fromtimestamp(value, WORKSPACE_TZ).date()


def calculate(start: datetime, amount: int, unit: str, policy: str) -> datetime:
    instant(start)
    if not 1 <= amount <= 10000 or unit not in UNITS or policy not in ("strict", "clamp"):
        raise ManagerError("Đơn vị, lượng hoặc quy tắc ngày cuối không hợp lệ.")
    try:
        if unit == "hours":
            return (start.astimezone(UTC) + timedelta(hours=amount)).astimezone(start.tzinfo)
        if unit == "days":
            result = start + timedelta(days=amount)
        else:
            total = start.year * 12 + start.month - 1 + amount * (12 if unit == "years" else 1)
            year, month = divmod(total, 12)
            month += 1
            maximum = monthrange(year, month)[1]
            if start.day > maximum and policy == "strict":
                raise ManagerError("Ngày tương ứng không tồn tại. Hãy nhập mốc thủ công.")
            result = start.replace(year=year, month=month, day=min(start.day, maximum))
        round_trip = result.astimezone(UTC).astimezone(start.tzinfo)
        alternative = result.replace(fold=1 - result.fold)
        if round_trip.replace(tzinfo=None) != result.replace(tzinfo=None) or alternative.utcoffset() != result.utcoffset():
            raise ManagerError("Giờ địa phương không tồn tại hoặc có hai cách hiểu. Hãy nhập mốc rõ múi giờ.")
        return result
    except (ValueError, OverflowError):
        raise ManagerError("Mốc tính nằm ngoài khoảng ngày giờ được hỗ trợ.") from None


def urgency(end_at: int | None, now: int, state: str = "open") -> str:
    if state != "open":
        return STATES[state]
    if end_at is None:
        return "Chờ xác nhận"
    remaining = end_at - now
    if remaining < 0:
        return "Quá hạn"
    if remaining == 0:
        return "Đến hạn"
    if remaining <= 86400:
        return "Cần ưu tiên"
    if remaining <= 7 * 86400:
        return "Sắp đến hạn"
    return "Trong hạn"


def offset_label(offset: int) -> str:
    if offset == -1:
        return "Quá hạn"
    if offset == 0:
        return "Đến hạn"
    if offset % 1440 == 0:
        return f"Trước {offset // 1440} ngày"
    if offset % 60 == 0:
        return f"Trước {offset // 60} giờ"
    return f"Trước {offset} phút"
