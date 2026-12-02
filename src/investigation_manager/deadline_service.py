import json
from contextlib import contextmanager
from datetime import date, datetime
from time import monotonic
from typing import Iterator

from sqlalchemy.engine import Connection, Engine

from .case_domain import clean_text, identity_key
from .deadline_domain import (
    CATEGORIES, DEFAULT_OFFSETS, MAX_OFFSET, UNITS, WORKSPACE_TZ, calculate,
    calendar_date, instant, now_stamp, show_time,
)
from .errors import ManagerError
from .persistence import append_audit

ENTRY_LIMIT = 50
DEADLINE_LIST = """
SELECT d.*, c.code AS case_code, c.title AS case_title, c.archived_at,
       active.end_at AS effective_end, active.basis AS effective_basis,
       applied_rule.state AS applied_rule_state, pending.id AS pending_id, pending.end_at AS proposed_end,
       pending.basis AS proposed_basis, pending.kind AS proposed_kind, pending.start_at AS proposed_start,
       pending.rule_id AS proposed_rule, r.source AS rule_source, r.code AS rule_code, r.version AS rule_version
FROM deadlines AS d
JOIN cases AS c ON c.id = d.case_id
LEFT JOIN deadline_versions AS active ON active.id = d.current_version
LEFT JOIN legal_rule_versions AS applied_rule ON applied_rule.id = active.rule_id
LEFT JOIN deadline_versions AS pending
    ON pending.deadline_id = d.id AND pending.confirmed_at IS NULL AND pending.discarded_at IS NULL
LEFT JOIN legal_rule_versions AS r ON r.id = pending.rule_id
"""


class DeadlineService:
    def __init__(self, engine: Engine, actor: str) -> None:
        self.engine = engine
        self.actor = actor
        self.clock_anchor: tuple[float, int] | None = None

    @contextmanager
    def _write(self) -> Iterator[Connection]:
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if connection.exec_driver_sql(
                "SELECT 1 FROM users WHERE id = ? AND role = 'operator'", (self.actor,)
            ).first() is None:
                raise ManagerError("Tài khoản hiện tại không có quyền cập nhật thời hạn.")
            yield connection

    @staticmethod
    def _case(connection: Connection, code: str):
        row = connection.exec_driver_sql(
            "SELECT id, type_id, archived_at FROM cases WHERE code_key = ?", (identity_key(code),)
        ).mappings().first()
        if row is None:
            raise ManagerError("Không tìm thấy mã hồ sơ.")
        return row

    @staticmethod
    def _match(connection: Connection, type_id: str, category: str, trigger: str, day: date):
        matches = connection.exec_driver_sql("""
            SELECT * FROM legal_rule_versions
            WHERE state = 'verified' AND case_type_id = ? AND category = ? AND trigger_name = ?
              AND effective_from <= ? AND (effective_to IS NULL OR effective_to > ?)
            LIMIT 2
        """, (type_id, category, trigger, day.isoformat(), day.isoformat())).mappings().all()
        if len(matches) != 1:
            raise ManagerError("Cần đúng một quy tắc đã kiểm chứng và có hiệu lực. Hãy nhập mốc thủ công.")
        return matches[0]

    def create(self, code: str, title: str, category: str, basis: str,
               end: datetime | None, start: datetime | None = None, trigger: str = "") -> int:
        title = clean_text(title, "Tên thời hạn", 200, required=True)
        basis = clean_text(basis, "Căn cứ", 1000, required=True)
        trigger = clean_text(trigger, "Sự kiện bắt đầu", 120)
        if category not in CATEGORIES:
            raise ManagerError("Nhóm thời hạn không hợp lệ.")
        with self._write() as connection:
            case = self._case(connection, code)
            if case["archived_at"] is not None:
                raise ManagerError("Hãy khôi phục hiển thị hồ sơ trước khi tạo thời hạn.")
            start_at = instant(start) if start else None
            rule_id = None
            if end is None:
                if start is None or not trigger:
                    raise ManagerError("Hãy nhập thời điểm và sự kiện bắt đầu để tra quy tắc.")
                rule = self._match(connection, case["type_id"], category, trigger, calendar_date(start_at))
                end = calculate(start.astimezone(WORKSPACE_TZ), rule["amount"], rule["unit"], rule["policy"])
                rule_id = rule["id"]
            deadline_id = connection.exec_driver_sql(
                "INSERT INTO deadlines(case_id,title,category,state) VALUES (?,?,?,'open')",
                (case["id"], title, category)
            ).lastrowid
            self._propose(connection, deadline_id, None, "initial", basis, trigger, rule_id, start_at, instant(end))
        return deadline_id

    def _propose(self, connection: Connection, deadline_id: int, base: int | None, kind: str,
                 basis: str, trigger: str, rule_id: int | None, start: int | None, end: int) -> None:
        if start is not None and start > end:
            raise ManagerError("Mốc kết thúc phải từ mốc bắt đầu trở đi.")
        connection.exec_driver_sql("""
            INSERT INTO deadline_versions(deadline_id,base_version,kind,basis,trigger_name,rule_id,
                                          start_at,end_at,proposed_at,proposed_by)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (deadline_id, base, kind, basis, trigger, rule_id, start, end, now_stamp(), self.actor))
        self._event(connection, deadline_id, "proposed", f"{show_time(end)} · {basis}")

    @staticmethod
    def _get(connection: Connection, deadline_id: int):
        row = connection.exec_driver_sql(DEADLINE_LIST + " WHERE d.id = ?", (deadline_id,)).mappings().first()
        if row is None:
            raise ManagerError("Không tìm thấy thời hạn.")
        return row

    @staticmethod
    def _open(row) -> None:
        if row["state"] != "open":
            raise ManagerError("Thời hạn đã hoàn thành hoặc hủy.")

    def revise(self, deadline_id: int, base: int | None, kind: str, end: datetime, basis: str) -> None:
        basis = clean_text(basis, "Căn cứ", 1000, required=True)
        end_at = instant(end)
        if kind not in ("extension", "adjustment", "initial") or (base is None) != (kind == "initial"):
            raise ManagerError("Loại thay đổi không hợp lệ.")
        with self._write() as connection:
            row = self._get(connection, deadline_id)
            self._open(row)
            if row["current_version"] != base or row["pending_id"] is not None:
                raise ManagerError("Mốc đã thay đổi hoặc đang có đề xuất. Hãy tải lại.")
            if kind == "extension" and end_at <= row["effective_end"]:
                raise ManagerError("Mốc gia hạn phải sau mốc đang hiệu lực.")
            start_at = None if base is None else connection.exec_driver_sql(
                "SELECT start_at FROM deadline_versions WHERE id = ?", (base,)
            ).scalar_one()
            self._propose(connection, deadline_id, base, kind, basis, "", None, start_at, end_at)

    def decide(self, deadline_id: int, proposal_id: int, confirm: bool) -> None:
        with self._write() as connection:
            row = self._get(connection, deadline_id)
            self._open(row)
            if row["pending_id"] != proposal_id:
                raise ManagerError("Đề xuất đã thay đổi. Hãy tải lại.")
            if not confirm:
                connection.exec_driver_sql(
                    "UPDATE deadline_versions SET discarded_at = ? WHERE id = ?", (now_stamp(), proposal_id)
                )
                self._event(connection, deadline_id, "discarded", show_time(row["proposed_end"]))
                return
            proposal = connection.exec_driver_sql(
                "SELECT * FROM deadline_versions WHERE id = ?", (proposal_id,)
            ).mappings().one()
            if proposal["base_version"] != row["current_version"]:
                raise ManagerError("Phiên bản gốc đã thay đổi. Hãy lập đề xuất khác.")
            if proposal["rule_id"] is not None:
                case = self._case(connection, row["case_code"])
                rule = self._match(connection, case["type_id"], row["category"], proposal["trigger_name"],
                                   calendar_date(proposal["start_at"]))
                if rule["id"] != proposal["rule_id"]:
                    raise ManagerError("Phiên bản quy tắc áp dụng đã thay đổi. Hãy lập đề xuất khác.")
            now = now_stamp()
            connection.exec_driver_sql(
                "UPDATE deadline_versions SET confirmed_at = ?, confirmed_by = ? WHERE id = ?",
                (now, self.actor, proposal_id),
            )
            connection.exec_driver_sql("UPDATE deadlines SET current_version = ? WHERE id = ?", (proposal_id, deadline_id))
            self._supersede(connection, row["current_version"], now)
            self._event(connection, deadline_id, f"confirmed_{proposal['kind']}", show_time(proposal["end_at"]))

    @staticmethod
    def _supersede(connection: Connection, version: int | None, now: int) -> None:
        if version is not None:
            connection.exec_driver_sql(
                "UPDATE deadline_alerts SET superseded_at = ? WHERE version_id = ? AND superseded_at IS NULL",
                (now, version),
            )

    def finish(self, deadline_id: int, version: int | None, state: str, reason: str) -> None:
        reason = clean_text(reason, "Lý do", 1000, required=True)
        if state not in ("completed", "cancelled"):
            raise ManagerError("Trạng thái không hợp lệ.")
        with self._write() as connection:
            row = self._get(connection, deadline_id)
            self._open(row)
            if row["current_version"] != version or (state == "completed" and version is None):
                raise ManagerError("Mốc chưa xác nhận hoặc đã thay đổi. Hãy tải lại.")
            now = now_stamp()
            connection.exec_driver_sql("UPDATE deadlines SET state = ? WHERE id = ?", (state, deadline_id))
            if row["pending_id"] is not None:
                connection.exec_driver_sql(
                    "UPDATE deadline_versions SET discarded_at = ? WHERE id = ?", (now, row["pending_id"])
                )
            self._supersede(connection, version, now)
            self._event(connection, deadline_id, state, reason)

    def _event(self, connection: Connection, deadline_id: int, action: str, detail: str) -> None:
        connection.exec_driver_sql("""
            INSERT INTO deadline_events(deadline_id,actor_id,action,occurred_at,detail) VALUES (?,?,?,?,?)
        """, (deadline_id, self.actor, action, now_stamp(), detail))
        append_audit(connection, self.actor, f"deadline_{action}")

    def list_deadlines(
        self, code: str = "", page: int = 0, state: str = "open", *,
        window: str = "all", now: int | None = None, limit: int = ENTRY_LIMIT + 1,
    ) -> list[dict]:
        filters, arguments = [], []
        if code.strip():
            filters.append("c.code_key = ?")
            arguments.append(identity_key(code))
        if state != "all":
            filters.append("d.state = ?")
            arguments.append(state)
        if window != "all":
            now = now_stamp() if now is None else now
            filters.append("d.state = 'open'")
            if window == "upcoming":
                filters.append("active.end_at BETWEEN ? AND ?")
                arguments.extend((now, now + 7 * 86400))
            elif window in ("overdue", "priority"):
                filters.append("active.end_at < ?" if window == "overdue" else "active.end_at <= ?")
                arguments.append(now if window == "overdue" else now + 7 * 86400)
            else:
                raise ManagerError("Khoảng thời hạn không hợp lệ.")
        query = DEADLINE_LIST + (" WHERE " + " AND ".join(filters) if filters else "")
        with self.engine.connect() as connection:
            rows = connection.exec_driver_sql(query + """
                ORDER BY active.end_at IS NULL, active.end_at, pending.end_at, d.id
                LIMIT ? OFFSET ?
            """, (*arguments, limit, page * ENTRY_LIMIT)).mappings()
            return [dict(row) for row in rows]

    def deadline(self, deadline_id: int) -> dict:
        with self.engine.connect() as connection:
            return dict(self._get(connection, deadline_id))

    def history(self, deadline_id: int, page: int = 0) -> list[dict]:
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql("""
                SELECT action,occurred_at,detail FROM deadline_events WHERE deadline_id = ?
                ORDER BY id DESC LIMIT ? OFFSET ?
            """, (deadline_id, ENTRY_LIMIT + 1, page * ENTRY_LIMIT)).mappings()]

    def save_rule(self, code: str, name: str, case_type_id: str, trigger: str, category: str, unit: str,
                  amount: int, policy: str, source: str, since: date, until: date | None) -> None:
        code = clean_text(code, "Mã quy tắc", 60, required=True).upper()
        name = clean_text(name, "Tên quy tắc", 200, required=True)
        trigger = clean_text(trigger, "Sự kiện bắt đầu", 120, required=True)
        source = clean_text(source, "Văn bản, điều, khoản, điểm", 1000, required=True)
        if category not in CATEGORIES or unit not in UNITS or not 1 <= amount <= 10000 or policy not in ("strict", "clamp"):
            raise ManagerError("Cấu hình quy tắc không hợp lệ.")
        if until is not None and until <= since:
            raise ManagerError("Ngày hết hiệu lực phải sau ngày bắt đầu.")
        with self._write() as connection:
            if connection.exec_driver_sql(
                "SELECT 1 FROM case_types WHERE id = ? AND enabled", (case_type_id,)
            ).first() is None:
                raise ManagerError("Hãy chọn loại hồ sơ đang sử dụng.")
            connection.exec_driver_sql("""
                INSERT INTO legal_rule_versions(code,version,name,case_type_id,trigger_name,category,unit,amount,
                                                policy,source,effective_from,effective_to,state)
                VALUES (?,(SELECT COALESCE(MAX(version),0)+1 FROM legal_rule_versions WHERE code=?),
                        ?,?,?,?,?,?,?,?,?,?,'draft')
            """, (code, code, name, case_type_id, trigger, category, unit, amount, policy, source,
                  since.isoformat(), until.isoformat() if until else None))
            append_audit(connection, self.actor, "deadline_rule_draft")

    def change_rule(self, rule_id: int, verify_rule: bool, evidence: str) -> None:
        evidence = clean_text(evidence, "Thông tin kiểm chứng hoặc thu hồi", 1000, required=True)
        with self._write() as connection:
            if verify_rule:
                result = connection.exec_driver_sql("""
                    UPDATE legal_rule_versions SET state='verified', verified_by=?, verified_at=?, verification=?
                    WHERE id = ? AND state = 'draft'
                """, (self.actor, str(now_stamp()), evidence, rule_id))
            else:
                result = connection.exec_driver_sql("""
                    UPDATE legal_rule_versions SET state='revoked',
                        verification=COALESCE(verification,'') || char(10) || ?
                    WHERE id = ? AND state = 'verified'
                """, ("Thu hồi: " + evidence, rule_id))
            if result.rowcount != 1:
                raise ManagerError("Trạng thái quy tắc đã thay đổi. Hãy tải lại.")
            append_audit(connection, self.actor, "deadline_rule_verified" if verify_rule else "deadline_rule_revoked")

    def rules(self, page: int = 0) -> list[dict]:
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql("""
                SELECT r.*, c.name AS type_name FROM legal_rule_versions r
                JOIN case_types c ON c.id = r.case_type_id
                ORDER BY r.id DESC LIMIT ? OFFSET ?
            """, (ENTRY_LIMIT + 1, page * ENTRY_LIMIT)).mappings()]

    @staticmethod
    def _setting(connection: Connection, key: str) -> str | None:
        return connection.exec_driver_sql("SELECT value FROM settings WHERE key = ?", (key,)).scalar_one_or_none()

    @staticmethod
    def _set(connection: Connection, key: str, value: str) -> None:
        connection.exec_driver_sql("""
            INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, value))

    def offsets(self) -> tuple[int, ...]:
        with self.engine.connect() as connection:
            return self._offsets(connection)

    def _offsets(self, connection: Connection) -> tuple[int, ...]:
        value = self._setting(connection, "deadline_offsets")
        return tuple(json.loads(value)) if value is not None else DEFAULT_OFFSETS

    def configure_alerts(self, offsets: tuple[int, ...]) -> None:
        if len(offsets) > 12 or any(type(value) is not int or not 1 <= value <= MAX_OFFSET for value in offsets):
            raise ManagerError("Dùng tối đa 12 ngưỡng từ 1 đến 525600 phút.")
        with self._write() as connection:
            self._set(connection, "deadline_offsets", json.dumps(sorted(set(offsets), reverse=True)))

    def scan(self, *, now: int | None = None, steady: float | None = None, acknowledge: bool = False) -> bool:
        now = now_stamp() if now is None else now
        steady = monotonic() if steady is None else steady
        with self._write() as connection:
            watermark = self._setting(connection, "deadline_clock_watermark")
            shifted = self.clock_anchor is not None and abs(
                (now - self.clock_anchor[1]) - (steady - self.clock_anchor[0])
            ) > 120
            if not acknowledge and (shifted or (watermark is not None and now < int(watermark) - 120)):
                return False
            self.clock_anchor = (steady, now)
            self._set(connection, "deadline_clock_watermark", str(now if acknowledge else max(now, int(watermark or now))))
            if acknowledge:
                append_audit(connection, self.actor, "deadline_clock_reviewed")
            for offset in (*self._offsets(connection), 0, -1):
                delta = -offset * 60 if offset >= 0 else 1
                connection.exec_driver_sql("""
                    INSERT OR IGNORE INTO deadline_alerts(version_id,offset_minutes,occurrence_at,observed_at)
                    SELECT v.id, ?, v.end_at + ?, ? FROM deadline_versions v
                    JOIN deadlines d ON d.current_version = v.id
                    WHERE d.state = 'open' AND v.end_at <= ? - ?
                """, (offset, delta, now, now, delta))
        return True

    def counts(self, now: int | None = None) -> tuple[int, int, int]:
        now = now_stamp() if now is None else now
        with self.engine.connect() as connection:
            return tuple(connection.exec_driver_sql("""
                SELECT COUNT(CASE WHEN v.end_at < ? THEN 1 END),
                       COUNT(CASE WHEN v.end_at BETWEEN ? AND ? THEN 1 END),
                       COUNT(CASE WHEN EXISTS (
                           SELECT 1 FROM deadline_versions p WHERE p.deadline_id=d.id
                           AND p.confirmed_at IS NULL AND p.discarded_at IS NULL
                       ) THEN 1 END)
                FROM deadlines d LEFT JOIN deadline_versions v ON v.id=d.current_version
                WHERE d.state='open'
            """, (now, now, now + 7 * 86400)).one())

    def alerts(self, page: int = 0, history: bool = False) -> list[dict]:
        where = "" if history else (
            """WHERE a.superseded_at IS NULL AND a.resolved_at IS NULL AND COALESCE(a.snoozed_until,0) <= ?
               AND NOT EXISTS (
                   SELECT 1 FROM deadline_alerts newer WHERE newer.version_id=a.version_id
                   AND newer.occurrence_at > a.occurrence_at
               )"""
        )
        arguments = () if history else (now_stamp(),)
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.exec_driver_sql(f"""
                SELECT a.*,d.id AS deadline_id,d.title,c.code AS case_code,v.end_at FROM deadline_alerts a
                JOIN deadline_versions v ON v.id=a.version_id JOIN deadlines d ON d.id=v.deadline_id
                JOIN cases c ON c.id=d.case_id
                {where} ORDER BY a.occurrence_at DESC,a.id DESC LIMIT ? OFFSET ?
            """, (*arguments, ENTRY_LIMIT + 1, page * ENTRY_LIMIT)).mappings()]

    def mark_alert(self, alert_id: int, action: str, minutes: int = 60) -> None:
        now = now_stamp()
        columns = {"read": ("read_at", now), "resolve": ("resolved_at", now),
                   "snooze": ("snoozed_until", now + minutes * 60)}
        if action not in columns or not 1 <= minutes <= MAX_OFFSET:
            raise ManagerError("Thao tác thông báo không hợp lệ.")
        column, value = columns[action]
        with self._write() as connection:
            result = connection.exec_driver_sql(
                f"UPDATE deadline_alerts SET {column}=? WHERE id=? AND superseded_at IS NULL AND resolved_at IS NULL",
                (value, alert_id),
            )
            if result.rowcount != 1:
                raise ManagerError("Thông báo đã xử lý hoặc được thay thế.")
