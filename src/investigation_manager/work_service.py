import csv
import io
import json
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator
from uuid import uuid4

from sqlalchemy.engine import Connection, Engine

from .case_domain import EVENT_LABELS, clean_text, identity_key
from .errors import ManagerError
from .files import atomic_output
from .persistence import append_audit
from .work_domain import RESULT_STATES, TASK_STATES, WORK_EVENTS, iso, today

PAGE_SIZE = 50
TIMELINE = """
    SELECT 'case' AS source, t.id, t.kind, t.occurred_on, t.recorded_at,
           t.detail, t.actor_id, t.corrects_id, c.code AS case_code
    FROM timeline_events t JOIN cases c ON c.id=t.case_id
    UNION ALL
    SELECT 'deadline', e.id, 'deadline_' || e.action, date(e.occurred_at,'unixepoch','+7 hours'),
           strftime('%Y-%m-%dT%H:%M:%f+00:00',e.occurred_at,'unixepoch'),
           e.detail,e.actor_id,NULL,c.code
    FROM deadline_events e JOIN deadlines d ON d.id=e.deadline_id JOIN cases c ON c.id=d.case_id
"""


class WorkService:
    def __init__(self, engine: Engine, actor: str, exports: Path) -> None:
        self.engine, self.actor, self.exports = engine, actor, exports

    @contextmanager
    def write(self) -> Iterator[Connection]:
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if connection.exec_driver_sql("SELECT 1 FROM users WHERE id=? AND role='operator'", (self.actor,)).first() is None:
                raise ManagerError("Tài khoản hiện tại không có quyền cập nhật công việc.")
            yield connection

    @staticmethod
    def case(connection: Connection, code: str, *, allow_archived: bool = False):
        row = connection.exec_driver_sql("SELECT * FROM cases WHERE code_key=?", (identity_key(code),)).mappings().first()
        if row is None:
            raise ManagerError("Không tìm thấy mã hồ sơ.")
        if not allow_archived and row["archived_at"] is not None:
            raise ManagerError("Hãy khôi phục hiển thị hồ sơ trước khi thêm dữ liệu.")
        return row

    @staticmethod
    def event(connection: Connection, actor: str, case_id: str, kind: str, day: date,
              detail: str, corrects: int | None = None) -> None:
        connection.exec_driver_sql("""
            INSERT INTO timeline_events(case_id,actor_id,kind,occurred_on,recorded_at,detail,corrects_id)
            VALUES (?,?,?,?,strftime('%Y-%m-%dT%H:%M:%f+00:00','now'),?,?)
        """, (case_id, actor, kind, iso(day), detail, corrects))
        append_audit(connection, actor, kind)

    @staticmethod
    def _row(connection: Connection, table: str, item_id: int):
        row = connection.exec_driver_sql(f"SELECT * FROM {table} WHERE id=?", (item_id,)).mappings().first()
        if row is None:
            raise ManagerError("Mục đã chọn không tồn tại.")
        return row

    @staticmethod
    def _require_version(row, version: int) -> None:
        if row["version"] != version:
            raise ManagerError("Dữ liệu đã thay đổi. Hãy tải lại.")

    def tasks(self, code: str = "", view: str = "all", page: int = 0, state: str = "") -> list[dict]:
        where, args = [], []
        if code.strip():
            where.append("c.code_key=?")
            args.append(identity_key(code))
        if state:
            where.append("t.status=?")
            args.append(state)
        if view in ("today", "upcoming", "overdue"):
            where.append("t.status NOT IN ('done','cancelled')")
            where.append({"today": "t.due_on=?", "upcoming": "t.due_on>?", "overdue": "t.due_on<?"}[view])
            args.append(iso(today()))
        sql = " WHERE " + " AND ".join(where) if where else ""
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql("""
                SELECT t.*,c.code AS case_code FROM tasks t JOIN cases c ON c.id=t.case_id
            """ + sql + " ORDER BY t.due_on IS NULL,t.due_on,t.priority DESC,t.id LIMIT ? OFFSET ?",
                (*args, PAGE_SIZE + 1, page * PAGE_SIZE)).mappings()]

    def task_detail(self, task_id: int) -> tuple[list[dict], list[dict]]:
        with self.engine.connect() as connection:
            checklist = [dict(row) for row in connection.exec_driver_sql(
                "SELECT id,label,checked FROM task_checklists WHERE task_id=? ORDER BY id", (task_id,)
            ).mappings()]
            dependencies = [dict(row) for row in connection.exec_driver_sql("""
                SELECT t.id,t.title,t.status FROM task_dependencies d JOIN tasks t ON t.id=d.requires_id
                WHERE d.task_id=? ORDER BY t.id
            """, (task_id,)).mappings()]
            return checklist, dependencies

    def save_task(self, code: str, title: str, details: str, owner: str, begins: date | None,
                  due: date | None, priority: int, notes: str, checklist: tuple[str, ...] = (), *,
                  task_id: int | None = None, version: int = 0) -> int:
        title = clean_text(title, "Tên công việc", 200, required=True)
        details = clean_text(details, "Nội dung", 3000)
        owner = clean_text(owner, "Người thực hiện", 120)
        notes = clean_text(notes, "Ghi chú", 3000)
        if priority not in (1, 2, 3) or (begins is not None and due is not None and begins > due):
            raise ManagerError("Mức ưu tiên hoặc khoảng ngày công việc không hợp lệ.")
        with self.write() as connection:
            if task_id is None:
                case_id = self.case(connection, code)["id"]
                task_id = self._create_task(connection, case_id, title, details, owner, begins, due, priority, notes)
                self._add_items(connection, task_id, checklist)
            else:
                row = self._row(connection, "tasks", task_id)
                self._require_version(row, version)
                connection.exec_driver_sql("""
                    UPDATE tasks SET title=?,details=?,owner=?,starts_on=?,due_on=?,priority=?,notes=?,version=version+1
                    WHERE id=?
                """, (title, details, owner, iso(begins), iso(due), priority, notes, task_id))
                self.event(connection, self.actor, row["case_id"], "task_edited", today(), title)
        return task_id

    def _create_task(self, connection: Connection, case_id: str, title: str, details: str = "", owner: str = "",
                     begins: date | None = None, due: date | None = None, priority: int = 2, notes: str = "") -> int:
        task_id = connection.exec_driver_sql("""
            INSERT INTO tasks(case_id,title,details,owner,starts_on,due_on,priority,status,notes,created_at)
            VALUES (?,?,?,?,?,?,?,'new',?,strftime('%Y-%m-%dT%H:%M:%f+00:00','now'))
        """, (case_id, title, details, owner, iso(begins), iso(due), priority, notes)).lastrowid
        self.event(connection, self.actor, case_id, "task_created", today(), title)
        return task_id

    @staticmethod
    def _items(items: tuple[str, ...]) -> tuple[str, ...]:
        if len(items) > 50:
            raise ManagerError("Một checklist nhận tối đa 50 mục.")
        return tuple(clean_text(value, "Mục checklist", 200, required=True) for value in items)

    def _add_items(self, connection: Connection, task_id: int, items: tuple[str, ...]) -> None:
        for item in self._items(items):
            connection.exec_driver_sql("INSERT INTO task_checklists(task_id,label) VALUES (?,?)", (task_id, item))

    def set_checklist(self, task_id: int, version: int, checked: tuple[int, ...],
                      new: tuple[str, ...]) -> None:
        with self.write() as connection:
            row = self._row(connection, "tasks", task_id)
            self._require_version(row, version)
            existing = {item[0] for item in connection.exec_driver_sql(
                "SELECT id FROM task_checklists WHERE task_id=?", (task_id,)
            )}
            if not set(checked) <= existing or len(existing) + len(new) > 50:
                raise ManagerError("Danh sách checklist không hợp lệ hoặc đã vượt 50 mục.")
            if row["status"] == "done" and (new or set(checked) != existing):
                raise ManagerError("Hãy mở lại công việc trước khi bỏ dấu hoàn thành hoặc thêm mục.")
            connection.exec_driver_sql("UPDATE task_checklists SET checked=0 WHERE task_id=?", (task_id,))
            if checked:
                connection.exec_driver_sql("UPDATE task_checklists SET checked=1 WHERE id=?", [(key,) for key in checked])
            self._add_items(connection, task_id, new)
            connection.exec_driver_sql("UPDATE tasks SET version=version+1 WHERE id=?", (task_id,))
            self.event(connection, self.actor, row["case_id"], "task_checklist", today(), row["title"])

    def set_dependencies(self, task_id: int, version: int, dependencies: tuple[int, ...]) -> None:
        if len(dependencies) > 50 or task_id in dependencies:
            raise ManagerError("Công việc không thể phụ thuộc chính nó hoặc có quá 50 mục phụ thuộc.")
        with self.write() as connection:
            row = self._row(connection, "tasks", task_id)
            self._require_version(row, version)
            for dependency in set(dependencies):
                target = self._row(connection, "tasks", dependency)
                if target["case_id"] != row["case_id"]:
                    raise ManagerError("Công việc phụ thuộc phải nằm trong cùng hồ sơ.")
                loop = connection.exec_driver_sql("""
                    WITH RECURSIVE ancestors(id) AS (
                        SELECT ? UNION SELECT d.requires_id FROM task_dependencies d
                        JOIN ancestors a ON a.id=d.task_id
                    ) SELECT 1 FROM ancestors WHERE id=?
                """, (dependency, task_id)).first()
                if loop is not None:
                    raise ManagerError("Quan hệ này tạo vòng phụ thuộc.")
                if row["status"] == "done" and target["status"] != "done":
                    raise ManagerError("Công việc hoàn thành chỉ nhận phụ thuộc đã hoàn thành.")
            connection.exec_driver_sql("DELETE FROM task_dependencies WHERE task_id=?", (task_id,))
            for dependency in sorted(set(dependencies)):
                connection.exec_driver_sql(
                    "INSERT INTO task_dependencies(task_id,requires_id) VALUES (?,?)", (task_id, dependency)
                )
            connection.exec_driver_sql("UPDATE tasks SET version=version+1 WHERE id=?", (task_id,))
            self.event(connection, self.actor, row["case_id"], "task_edited", today(), row["title"] + " · cập nhật phụ thuộc")

    def task_status(self, task_id: int, version: int, status: str, outcome: str) -> None:
        if status not in TASK_STATES:
            raise ManagerError("Trạng thái công việc không hợp lệ.")
        outcome = clean_text(outcome, "Kết quả", 3000)
        with self.write() as connection:
            row = self._row(connection, "tasks", task_id)
            self._require_version(row, version)
            if status == "done":
                if connection.exec_driver_sql(
                    "SELECT 1 FROM task_checklists WHERE task_id=? AND NOT checked LIMIT 1", (task_id,)
                ).first() or connection.exec_driver_sql("""
                    SELECT 1 FROM task_dependencies d JOIN tasks t ON t.id=d.requires_id
                    WHERE d.task_id=? AND t.status<>'done' LIMIT 1
                """, (task_id,)).first():
                    raise ManagerError("Hãy hoàn thành checklist và công việc phụ thuộc trước.")
            elif row["status"] == "done" and connection.exec_driver_sql("""
                    SELECT 1 FROM task_dependencies d JOIN tasks t ON t.id=d.task_id
                    WHERE d.requires_id=? AND t.status='done' LIMIT 1
                """, (task_id,)).first():
                raise ManagerError("Hãy mở lại các công việc đã hoàn thành đang phụ thuộc mục này trước.")
            day = today()
            completed = (row["completed_on"] or iso(day)) if status == "done" else None
            connection.exec_driver_sql("""
                UPDATE tasks SET status=?,outcome=?,completed_on=?,version=version+1 WHERE id=?
            """, (status, outcome, completed, task_id))
            self.event(connection, self.actor, row["case_id"], "task_status", day,
                       f"{row['title']} · {TASK_STATES[status]}" + (f" · {outcome}" if outcome else ""))

    def progress(self, code: str) -> tuple[int, int]:
        with self.engine.connect() as connection:
            case = self.case(connection, code, allow_archived=True)
            return tuple(connection.exec_driver_sql("""
                SELECT count(CASE WHEN status='done' THEN 1 END),count(*)
                FROM tasks WHERE case_id=? AND status<>'cancelled'
            """, (case["id"],)).one())

    def save_template(self, type_id: str, title: str, checklist: tuple[str, ...]) -> None:
        title = clean_text(title, "Tên mẫu", 200, required=True)
        with self.write() as connection:
            connection.exec_driver_sql("""
                INSERT INTO task_templates(case_type_id,title,checklist) VALUES (?,?,?)
                ON CONFLICT(case_type_id,title) DO UPDATE SET checklist=excluded.checklist
            """, (type_id, title, json.dumps(self._items(checklist), ensure_ascii=False)))
            append_audit(connection, self.actor, "task_template_saved")

    def templates(self, code: str) -> list[dict]:
        with self.engine.connect() as connection:
            case = self.case(connection, code)
            return [dict(row) for row in connection.exec_driver_sql(
                "SELECT * FROM task_templates WHERE case_type_id=? ORDER BY id", (case["type_id"],)
            ).mappings()]

    def apply_templates(self, code: str, selected: tuple[int, ...]) -> None:
        with self.write() as connection:
            case = self.case(connection, code)
            for key in dict.fromkeys(selected):
                template = self._row(connection, "task_templates", key)
                if template["case_type_id"] != case["type_id"]:
                    raise ManagerError("Mẫu không thuộc loại hồ sơ đã chọn.")
                task_id = self._create_task(connection, case["id"], template["title"])
                self._add_items(connection, task_id, tuple(json.loads(template["checklist"])))

    def results(self, code: str = "", state: str = "waiting", page: int = 0) -> list[dict]:
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql("""
                SELECT r.*,c.code AS case_code,
                       (SELECT count(*) FROM follow_up_history h WHERE h.result_id=r.id) AS follow_count
                FROM pending_results r JOIN cases c ON c.id=r.case_id
                WHERE (?='' OR c.code_key=?) AND (
                    ?='all' OR r.state=? OR (?='follow' AND r.state='waiting' AND r.follow_on<=?)
                )
                ORDER BY r.follow_on IS NULL,r.follow_on,r.id LIMIT ? OFFSET ?
            """, (code.strip(), identity_key(code), state, state, state, iso(today()),
                  PAGE_SIZE + 1, page * PAGE_SIZE)).mappings()]

    def save_result(self, code: str, title: str, agency: str, document: str, sent: date,
                    required: date | None, expected: date | None, follow: date | None,
                    deadline_id: int | None = None, *, result_id: int | None = None, version: int = 0) -> None:
        title = clean_text(title, "Yêu cầu", 200, required=True)
        agency = clean_text(agency, "Đơn vị", 160)
        document = clean_text(document, "Số văn bản", 100)
        if any(value is not None and value < sent for value in (required, expected, follow)):
            raise ManagerError("Các mốc theo dõi phải từ ngày gửi trở đi.")
        with self.write() as connection:
            row = None if result_id is None else self._row(connection, "pending_results", result_id)
            case_id = self.case(connection, code)["id"] if row is None else row["case_id"]
            if deadline_id is not None and connection.exec_driver_sql(
                "SELECT 1 FROM deadlines WHERE id=? AND case_id=?", (deadline_id, case_id)
            ).first() is None:
                raise ManagerError("Thời hạn tham chiếu phải cùng hồ sơ.")
            values = (title, agency, document, iso(sent), iso(required), iso(expected), iso(follow), deadline_id)
            if row is None:
                connection.exec_driver_sql("""
                    INSERT INTO pending_results(title,agency,document_no,sent_on,required_on,expected_on,follow_on,
                                                deadline_id,case_id,state)
                    VALUES (?,?,?,?,?,?,?,?,?,'waiting')
                """, (*values, case_id))
                self.event(connection, self.actor, case_id, "result_sent", sent, title)
            else:
                self._require_version(row, version)
                if row["state"] != "waiting":
                    raise ManagerError("Chỉ sửa được kết quả đang chờ.")
                connection.exec_driver_sql("""
                    UPDATE pending_results SET title=?,agency=?,document_no=?,sent_on=?,required_on=?,
                        expected_on=?,follow_on=?,deadline_id=?,version=version+1 WHERE id=?
                """, (*values, result_id))
                self.event(connection, self.actor, case_id, "result_edited", today(), title)

    def follow_up(self, result_id: int, version: int, occurred: date, note: str, next_follow: date | None) -> None:
        note = clean_text(note, "Nội dung đôn đốc", 1000, required=True)
        if next_follow is not None and next_follow < occurred:
            raise ManagerError("Lần đôn đốc tiếp theo phải từ ngày đôn đốc trở đi.")
        with self.write() as connection:
            row = self._row(connection, "pending_results", result_id)
            self._require_version(row, version)
            if row["state"] != "waiting" or iso(occurred) < row["sent_on"]:
                raise ManagerError("Kiểm tra trạng thái và ngày đôn đốc.")
            connection.exec_driver_sql("""
                INSERT INTO follow_up_history(result_id,occurred_on,note,actor_id,recorded_at)
                VALUES (?,?,?,?,strftime('%Y-%m-%dT%H:%M:%f+00:00','now'))
            """, (result_id, iso(occurred), note, self.actor))
            connection.exec_driver_sql(
                "UPDATE pending_results SET follow_on=?,version=version+1 WHERE id=?", (iso(next_follow), result_id)
            )
            self.event(connection, self.actor, row["case_id"], "result_followed", occurred, f"{row['title']} · {note}")

    def close_result(self, result_id: int, version: int, state: str, day: date, note: str) -> None:
        if state not in RESULT_STATES or state == "waiting":
            raise ManagerError("Trạng thái kết quả không hợp lệ.")
        note = clean_text(note, "Nội dung", 3000, required=True)
        with self.write() as connection:
            row = self._row(connection, "pending_results", result_id)
            self._require_version(row, version)
            if row["state"] != "waiting" or iso(day) < row["sent_on"]:
                raise ManagerError("Kiểm tra trạng thái và ngày xử lý kết quả.")
            connection.exec_driver_sql("""
                UPDATE pending_results SET state=?,received_on=?,outcome=?,version=version+1 WHERE id=?
            """, (state, iso(day) if state == "received" else None, note, result_id))
            self.event(connection, self.actor, row["case_id"], f"result_{state}", day, f"{row['title']} · {note}")

    def follow_count(self) -> int:
        with self.engine.connect() as connection:
            return connection.exec_driver_sql(
                "SELECT count(*) FROM pending_results WHERE state='waiting' AND follow_on<=?", (iso(today()),)
            ).scalar_one()

    def today_count(self) -> int:
        with self.engine.connect() as connection:
            return connection.exec_driver_sql(
                "SELECT count(*) FROM tasks WHERE due_on=? AND status NOT IN ('done','cancelled')",
                (iso(today()),),
            ).scalar_one()

    def follow_history(self, result_id: int) -> list[dict]:
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql("""
                SELECT occurred_on,note FROM follow_up_history WHERE result_id=? ORDER BY id DESC LIMIT 50
            """, (result_id,)).mappings()]

    def manual_event(self, code: str, kind: str, day: date, detail: str, corrects: int | None = None) -> None:
        detail = clean_text(detail, "Nội dung nhật ký", 3000, required=True)
        if kind not in ("manual_document", "manual_note", "correction") or (kind == "correction") != (corrects is not None):
            raise ManagerError("Loại sự kiện hoặc mục đính chính không hợp lệ.")
        with self.write() as connection:
            case = self.case(connection, code)
            if corrects is not None and connection.exec_driver_sql(
                "SELECT 1 FROM timeline_events WHERE id=? AND case_id=? AND kind IN ('manual_document','manual_note','correction')",
                (corrects, case["id"]),
            ).first() is None:
                raise ManagerError("Chỉ đính chính được mục đã nhập thủ công trong cùng hồ sơ.")
            self.event(connection, self.actor, case["id"], kind, day, detail, corrects)

    @staticmethod
    def _timeline_filters(since: date | None, until: date | None) -> None:
        if since is not None and until is not None and since > until:
            raise ManagerError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")

    def timeline(self, code: str = "", since: date | None = None, until: date | None = None,
                 page: int = 0) -> list[dict]:
        self._timeline_filters(since, until)
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql(f"""
                SELECT e.* FROM ({TIMELINE}) e JOIN cases c ON c.code=e.case_code
                WHERE (?='' OR c.code_key=?) AND (? IS NULL OR e.occurred_on>=?)
                  AND (? IS NULL OR e.occurred_on<=?)
                ORDER BY e.occurred_on DESC,e.recorded_at DESC,e.source,e.id DESC LIMIT ? OFFSET ?
            """, (code.strip(), identity_key(code), iso(since), iso(since), iso(until), iso(until),
                  PAGE_SIZE + 1, page * PAGE_SIZE)).mappings()]

    def export_timeline(self, code: str, since: date, until: date) -> Path:
        self._timeline_filters(since, until)
        if not code.strip():
            raise ManagerError("Hãy chọn mã hồ sơ để xuất nhật ký.")
        destination = self.exports / f"nhat-ky-{uuid4()}.csv"
        with self.write() as connection:
            self.case(connection, code, allow_archived=True)
            rows = connection.exec_driver_sql(f"""
                SELECT e.* FROM ({TIMELINE}) e JOIN cases c ON c.code=e.case_code
                WHERE c.code_key=? AND e.occurred_on BETWEEN ? AND ?
                ORDER BY e.occurred_on,e.recorded_at,e.source,e.id
            """, (identity_key(code), iso(since), iso(until))).mappings()
            with atomic_output(destination) as raw:
                stream = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                try:
                    writer = csv.writer(stream)
                    writer.writerow(("Mã hồ sơ", "Loại sự kiện", "Ngày diễn ra", "Giờ ghi UTC", "Nội dung", "Đính chính mục"))
                    for row in rows:
                        values = (row["case_code"], event_label(row["kind"]), row["occurred_on"],
                                  row["recorded_at"], row["detail"], row["corrects_id"])
                        writer.writerow(csv_cell(value) for value in values)
                    stream.flush()
                finally:
                    stream.detach()
            append_audit(connection, self.actor, "timeline_exported")
        return destination


def csv_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def event_label(kind: str) -> str:
    deadline = {
        "deadline_proposed": "Đề xuất thời hạn", "deadline_confirmed_initial": "Xác nhận thời hạn",
        "deadline_confirmed_extension": "Gia hạn thời hạn", "deadline_confirmed_adjustment": "Điều chỉnh thời hạn",
        "deadline_discarded": "Bỏ đề xuất thời hạn", "deadline_completed": "Hoàn thành thời hạn",
        "deadline_cancelled": "Hủy thời hạn",
    }
    return WORK_EVENTS.get(kind) or EVENT_LABELS.get(kind) or deadline.get(kind, kind)
