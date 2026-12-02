from datetime import date, datetime, time

from .case_domain import clean_text, identity_key
from .deadline_domain import WORKSPACE_TZ, instant
from .errors import ManagerError
from .persistence import append_audit
from .work_domain import REPEATS, clock, days, iso, occurrence, period
from .work_service import WorkService


class CalendarService:
    def __init__(self, work: WorkService) -> None:
        self.work = work

    def save_series(self, code: str, title: str, starts: date, at: str, repeat: str, until: date | None, *,
                    event_id: int | None = None, version: int = 0) -> None:
        title = clean_text(title, "Tên sự kiện", 200, required=True)
        at = clock(at)
        if repeat not in REPEATS or (until is not None and (repeat == "none" or until < starts)):
            raise ManagerError("Quy tắc lặp hoặc ngày kết thúc không hợp lệ.")
        with self.work.write() as connection:
            case_id = self.work.case(connection, code)["id"] if code.strip() else None
            values = (case_id, title, iso(starts), at, repeat, iso(until))
            if event_id is None:
                connection.exec_driver_sql("""
                    INSERT INTO calendar_events(case_id,title,starts_on,start_time,repeat,until_on) VALUES (?,?,?,?,?,?)
                """, values)
            else:
                row = self.work._row(connection, "calendar_events", event_id)
                self.work._require_version(row, version)
                if row["cancelled"]:
                    raise ManagerError("Chuỗi lịch đã hủy.")
                exceptions = connection.exec_driver_sql(
                    "SELECT original_on FROM calendar_overrides WHERE event_id=?", (event_id,)
                ).scalars()
                if any(not occurrence(date.fromisoformat(day), starts, repeat, until) for day in exceptions):
                    raise ManagerError("Chuỗi mới phải giữ các ngày gốc đã có ngoại lệ.")
                connection.exec_driver_sql("""
                    UPDATE calendar_events SET case_id=?,title=?,starts_on=?,start_time=?,
                        repeat=?,until_on=?,version=version+1 WHERE id=?
                """, (*values, event_id))
            append_audit(connection, self.work.actor, "calendar_series_saved")

    def save_occurrence(self, event_id: int, version: int, original: date, moved: date,
                        at: str, title: str, *, cancelled: bool = False) -> None:
        at = clock(at)
        title = clean_text(title, "Tên sự kiện", 200, required=True)
        with self.work.write() as connection:
            row = self.work._row(connection, "calendar_events", event_id)
            self.work._require_version(row, version)
            if row["cancelled"] or not occurrence(
                original, date.fromisoformat(row["starts_on"]), row["repeat"],
                date.fromisoformat(row["until_on"]) if row["until_on"] else None,
            ):
                raise ManagerError("Ngày đã chọn không thuộc chuỗi lịch hiện tại.")
            connection.exec_driver_sql("""
                INSERT INTO calendar_overrides(event_id,original_on,moved_on,start_time,title,cancelled)
                VALUES (?,?,?,?,?,?) ON CONFLICT(event_id,original_on) DO UPDATE SET
                  moved_on=excluded.moved_on,start_time=excluded.start_time,title=excluded.title,cancelled=excluded.cancelled
            """, (event_id, iso(original), iso(moved), at, title, int(cancelled)))
            connection.exec_driver_sql("UPDATE calendar_events SET version=version+1 WHERE id=?", (event_id,))
            append_audit(connection, self.work.actor, "calendar_occurrence_updated")

    def cancel_series(self, event_id: int, version: int) -> None:
        with self.work.write() as connection:
            row = self.work._row(connection, "calendar_events", event_id)
            self.work._require_version(row, version)
            connection.exec_driver_sql("UPDATE calendar_events SET cancelled=1,version=version+1 WHERE id=?", (event_id,))
            append_audit(connection, self.work.actor, "calendar_series_cancelled")

    def agenda(self, anchor: date, mode: str, code: str = "", source: str = "all") -> list[dict]:
        since, until = period(anchor, mode)
        key = identity_key(code)
        with self.work.engine.connect() as connection:
            entries = []
            if source in ("all", "personal"):
                entries.extend(self._personal(connection, since, until, key))
            if source in ("all", "deadline"):
                args = (
                    key, key, instant(datetime.combine(since, time.min, WORKSPACE_TZ)),
                    instant(datetime.combine(until, time.max, WORKSPACE_TZ)),
                )
                for row in connection.exec_driver_sql("""
                    SELECT c.code,v.end_at,d.title,d.id FROM deadlines d
                    JOIN cases c ON c.id=d.case_id JOIN deadline_versions v ON v.id=d.current_version
                    WHERE d.state='open' AND (?='' OR c.code_key=?) AND v.end_at BETWEEN ? AND ?
                """, args).mappings():
                    local = datetime.fromtimestamp(row["end_at"], WORKSPACE_TZ)
                    entries.append(dict(source="deadline", case_code=row["code"], title=row["title"],
                                        day=iso(local.date()), at=local.strftime("%H:%M"), item_id=row["id"]))
            for kind, field in (("task", "due_on"), ("required", "required_on"),
                                ("expected", "expected_on"), ("follow", "follow_on")):
                if source not in ("all", kind):
                    continue
                table, condition = ("tasks", "x.status != 'cancelled'") if kind == "task" else (
                    "pending_results", "x.state = 'waiting'"
                )
                rows = connection.exec_driver_sql(f"""
                    SELECT c.code AS case_code,x.title,x.{field} AS day,x.id AS item_id
                    FROM {table} x JOIN cases c ON c.id=x.case_id
                    WHERE {condition} AND (?='' OR c.code_key=?) AND x.{field} BETWEEN ? AND ?
                """, (key, key, iso(since), iso(until))).mappings()
                entries.extend(dict(row, source=kind, at="") for row in rows)
        return sorted(entries, key=lambda event: (event["day"], event["at"], event["source"], event["item_id"]))

    @staticmethod
    def _personal(connection, since: date, until: date, key: str) -> list[dict]:
        def base_query(joined: bool):
            extra = """
                JOIN calendar_overrides o ON o.event_id=e.id
                WHERE NOT o.cancelled AND o.moved_on BETWEEN ? AND ?
            """ if joined else """
                WHERE e.starts_on<=? AND (e.until_on IS NULL OR e.until_on>=?)
                AND (e.repeat<>'none' OR e.starts_on>=?)
            """
            overrides = ",o.original_on,o.moved_on,o.start_time AS override_time,o.title AS override_title" if joined else ""
            return (
                "SELECT e.*,COALESCE(c.code,'') AS case_code" + overrides
                + " FROM calendar_events e LEFT JOIN cases c ON c.id=e.case_id " + extra
                + " AND NOT e.cancelled AND (?='' OR c.code_key=?)"
            )

        moved = connection.exec_driver_sql(base_query(True), (iso(since), iso(until), key, key)).mappings()
        entries = [CalendarService._entry(row, row["original_on"], row["moved_on"],
                                          row["override_time"], row["override_title"]) for row in moved]
        overrides = {(row[0], row[1]) for row in connection.exec_driver_sql("""
            SELECT event_id,original_on FROM calendar_overrides WHERE original_on BETWEEN ? AND ?
        """, (iso(since), iso(until)))}
        regular = connection.exec_driver_sql(base_query(False), (iso(until), iso(since), iso(since), key, key)).mappings()
        for row in regular:
            start = date.fromisoformat(row["starts_on"])
            end = date.fromisoformat(row["until_on"]) if row["until_on"] else None
            for day in days(max(start, since), min(end, until) if end is not None else until):
                stamp = iso(day)
                if (row["id"], stamp) not in overrides and occurrence(day, start, row["repeat"], end):
                    entries.append(CalendarService._entry(row, stamp, stamp, row["start_time"], row["title"]))
        return entries

    @staticmethod
    def _entry(row, original, day, at, title) -> dict:
        return dict(row, original_on=original, day=day, at=at, title=title, series_title=row["title"],
                    source="personal", item_id=row["id"])
