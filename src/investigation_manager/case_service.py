from dataclasses import asdict
from datetime import date
from uuid import uuid4

from sqlalchemy import Integer, MetaData, column, exists, func, literal, or_, select, table, tuple_
from sqlalchemy.engine import Connection, Engine

from .case_domain import (
    FIELD_LABELS, PRIORITIES, REPORT_GROUPS, STATUSES, TRANSITIONS, CaseCursor, CaseDetail,
    CaseDraft, CaseEvent, CaseFilters, CasePage, CaseSummary, CaseType, clean_text, display_value,
    identity_key, search_key,
)
from .errors import ManagerError
from .persistence import append_audit, utc_now

PAGE_SIZE = 50


class CaseService:
    def __init__(self, engine: Engine, actor: str) -> None:
        self.engine = engine
        self.actor = actor
        schema = MetaData()
        names = ("case_types", "cases", "tags", "case_tags", "timeline_events", "case_status_history")
        with engine.connect() as connection:
            schema.reflect(bind=connection, only=names, resolve_fks=False)
        self.types = schema.tables["case_types"]
        self.cases = schema.tables["cases"]
        self.tags = schema.tables["tags"]
        self.case_tags = schema.tables["case_tags"]
        self.timeline = schema.tables["timeline_events"]
        self.status_history = schema.tables["case_status_history"]

    def list_types(self) -> tuple[CaseType, ...]:
        table = self.types
        statement = select(table.c.id, table.c.name, table.c.report_group, table.c.enabled).order_by(
            table.c.enabled.desc(), table.c.search_name, table.c.id
        )
        with self.engine.connect() as connection:
            return tuple(CaseType(*row) for row in connection.execute(statement))

    def status_counts(self) -> dict[str, int]:
        cases = self.cases.c
        statement = select(cases.status, func.count()).where(cases.archived_at.is_(None)).group_by(cases.status)
        with self.engine.connect() as connection:
            return {state: count for state, count in connection.execute(statement)}

    def save_type(self, name: str, group: str, enabled: bool, type_id: str | None = None) -> None:
        name = clean_text(name, "Tên loại hồ sơ", 100, required=True)
        if group not in REPORT_GROUPS:
            raise ManagerError("Nhóm thống kê không hợp lệ.")
        table = self.types
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            key = identity_key(name)
            existing = connection.execute(select(table.c.id).where(table.c.name_key == key)).scalar_one_or_none()
            if existing is not None and existing != type_id:
                raise ManagerError("Tên loại hồ sơ đã tồn tại.")
            fields = dict(name=name, name_key=key, search_name=search_key(name), report_group=group, enabled=enabled)
            if type_id is None:
                connection.execute(table.insert().values(id=str(uuid4()), **fields))
            elif not connection.execute(table.update().where(table.c.id == type_id).values(**fields)).rowcount:
                raise ManagerError("Loại hồ sơ không còn tồn tại.")
            append_audit(connection, self.actor, "case_type_saved")

    def list_cases(self, filters: CaseFilters = CaseFilters(), cursor: CaseCursor | None = None) -> CasePage:
        cases, types = self.cases, self.types
        columns = cases.c
        conditions = []
        if filters.visibility == "open":
            conditions.append(columns.archived_at.is_(None))
        elif filters.visibility == "archived":
            conditions.append(columns.archived_at.is_not(None))
        for field_column, value in ((columns.type_id, filters.type_id), (columns.status, filters.status), (columns.priority, filters.priority)):
            if value is not None:
                conditions.append(field_column == value)
        label = types.c.name.label("type_name")
        for token in search_key(filters.query[:160]).split()[:16]:
            tags_match = exists(
                select(1).select_from(self.case_tags.join(self.tags))
                .where(self.case_tags.c.case_id == columns.id, func.instr(self.tags.c.search_name, token) > 0)
            )
            conditions.append(or_(func.instr(columns.search_text, token) > 0, func.instr(types.c.search_name, token) > 0, tags_match))
        sort_columns = {
            "priority": (columns.priority, columns.updated_at),
            "updated": (columns.updated_at,),
            "received": (columns.received_on,),
        }
        fields = [columns[field] if field != "type_name" else label for field in CaseSummary.__dataclass_fields__]
        if filters.sort == "deadline":
            deadlines = table("deadlines", column("case_id"), column("state"), column("current_version"))
            versions = table("deadline_versions", column("id"), column("end_at", Integer()))
            nearest = select(func.min(versions.c.end_at)).select_from(
                deadlines.join(versions, deadlines.c.current_version == versions.c.id)
            ).where(deadlines.c.case_id == columns.id, deadlines.c.state == "open").scalar_subquery()
            rank = (-func.coalesce(nearest, 253402300799)).cast(Integer).label("deadline_rank")
            sort_columns["deadline"] = (rank,)
            fields.append(rank)
        ordering = (columns.pinned, *sort_columns[filters.sort], columns.id)
        if cursor is not None:
            conditions.append(tuple_(*ordering) < tuple_(*(
                literal(value, type_=column.type)
                for column, value in zip(ordering, cursor, strict=True)
            )))
        statement = (
            select(*fields).select_from(cases.join(types)).where(*conditions)
            .order_by(*(column.desc() for column in ordering)).limit(PAGE_SIZE + 1)
        )
        with self.engine.connect() as connection:
            values = connection.execute(statement).mappings().all()
        rows = tuple(CaseSummary(**{field: row[field] for field in CaseSummary.__dataclass_fields__}) for row in values)
        if len(rows) <= PAGE_SIZE:
            return CasePage(rows, None)
        last = values[PAGE_SIZE - 1]
        return CasePage(rows[:PAGE_SIZE], tuple(last[column.name] for column in ordering))

    def detail(self, case_id: str, before: int | None = None) -> tuple[CaseDetail, tuple[CaseEvent, ...], bool]:
        timeline = self.timeline
        statement = select(
            timeline.c.id, timeline.c.kind, timeline.c.occurred_on, timeline.c.recorded_at, timeline.c.detail
        ).where(timeline.c.case_id == case_id)
        if before is not None:
            statement = statement.where(timeline.c.id < before)
        with self.engine.connect() as connection:
            record = self._detail(connection, case_id)
            events = tuple(CaseEvent(*row) for row in connection.execute(statement.order_by(timeline.c.id.desc()).limit(51)))
        return record, events[:50], len(events) > 50

    def save(self, draft: CaseDraft, current: CaseDetail | None = None) -> str:
        draft = draft.clean()
        cases = self.cases
        code = identity_key(draft.code)
        case_id = current.id if current else str(uuid4())
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            before = self._require_current(connection, current) if current else None
            if before is not None:
                self._require_active(before)
            case_type = connection.execute(select(self.types).where(self.types.c.id == draft.type_id)).mappings().one_or_none()
            if case_type is None or (not case_type["enabled"] and (before is None or before.draft.type_id != draft.type_id)):
                raise ManagerError("Hãy chọn một loại hồ sơ đang sử dụng.")
            duplicate = connection.execute(
                select(cases.c.id).where(cases.c.code_key == code, cases.c.id != case_id)
            ).scalar_one_or_none()
            if duplicate:
                raise ManagerError("Mã quản lý hồ sơ đã tồn tại.")
            if before is not None:
                first_status = connection.execute(select(func.min(self.status_history.c.effective_on)).where(
                    self.status_history.c.case_id == case_id
                )).scalar_one()
                if first_status is not None and draft.received_on > first_status:
                    raise ManagerError("Ngày tiếp nhận phải từ ngày chuyển trạng thái đầu tiên trở về trước.")
            now = utc_now()
            values = asdict(draft)
            tags = values.pop("tags")
            status = before.status if before else "received"
            values.update(code_key=code, search_text=self._search_text(draft, status), updated_at=now)
            if before is None:
                connection.execute(cases.insert().values(
                    id=case_id, status=status, pinned=False, created_at=now, row_version=1, **values
                ))
                self._event(connection, case_id, "received", draft.received_on, now, "")
                if draft.assigned_on is not None:
                    self._event(connection, case_id, "assigned", draft.assigned_on, now, self._assignment(draft))
            else:
                changes = self._changes(before, draft, case_type["name"])
                if not changes:
                    return case_id
                self._update(connection, before, **values)
                self._event(connection, case_id, "edited", date.today(), now, changes)
                if draft.assigned_on is not None and (draft.assigned_on, draft.owner, draft.unit) != (
                    before.draft.assigned_on, before.draft.owner, before.draft.unit
                ):
                    self._event(connection, case_id, "assigned", draft.assigned_on, now, self._assignment(draft))
            self._write_tags(connection, case_id, tags)
            append_audit(connection, self.actor, "case_created" if before is None else "case_edited")
        return case_id

    def transition(self, current: CaseDetail, target: str, effective_on: date, reason: str) -> None:
        reason = clean_text(reason, "Lý do", 1000, required=True)
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            before = self._require_current(connection, current)
            self._require_active(before)
            if target not in TRANSITIONS[before.status]:
                raise ManagerError("Không thể chuyển sang trạng thái đã chọn.")
            history = self.status_history
            recent = connection.execute(select(history.c.effective_on).where(
                history.c.case_id == before.id
            ).order_by(history.c.id.desc()).limit(1)).scalar_one_or_none()
            if type(effective_on) is not date or effective_on < (recent or before.draft.received_on):
                raise ManagerError("Ngày hiệu lực phải từ ngày tiếp nhận hoặc lần chuyển trạng thái gần nhất trở đi.")
            now = utc_now()
            self._update(
                connection, before, status=target, closed_on=effective_on if target == "closed" else None,
                updated_at=now, search_text=self._search_text(before.draft, target),
            )
            connection.execute(history.insert().values(
                case_id=before.id, actor_id=self.actor, from_status=before.status, to_status=target,
                effective_on=effective_on, recorded_at=now, reason=reason,
            ))
            kind = {"suspended": "resumed", "closed": "reopened"}.get(before.status, "status_changed")
            self._event(connection, before.id, kind, effective_on, now, f"{STATUSES[before.status]} → {STATUSES[target]}\nLý do: {reason}")
            append_audit(connection, self.actor, f"case_{kind}")

    def set_pinned(self, current: CaseDetail, pinned: bool) -> None:
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            before = self._require_current(connection, current)
            self._require_active(before)
            if before.pinned != pinned:
                kind, now = ("pinned" if pinned else "unpinned"), utc_now()
                self._update(connection, before, pinned=pinned, updated_at=now)
                self._event(connection, before.id, kind, date.today(), now, "")
                append_audit(connection, self.actor, f"case_{kind}")

    def set_archived(self, current: CaseDetail, archived: bool) -> None:
        with self.engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            before = self._require_current(connection, current)
            if bool(before.archived_at) != archived:
                kind, now = ("archived" if archived else "unarchived"), utc_now()
                self._update(connection, before, archived_at=now if archived else None, updated_at=now)
                self._event(connection, before.id, kind, date.today(), now, "")
                append_audit(connection, self.actor, f"case_{kind}")

    def _detail(self, connection: Connection, case_id: str) -> CaseDetail:
        row = connection.execute(
            select(self.cases, self.types.c.name.label("type_name"))
            .select_from(self.cases.join(self.types)).where(self.cases.c.id == case_id)
        ).mappings().one_or_none()
        if row is None:
            raise ManagerError("Hồ sơ không còn tồn tại.")
        tags = tuple(connection.execute(
            select(self.tags.c.name).select_from(self.tags.join(self.case_tags))
            .where(self.case_tags.c.case_id == case_id).order_by(self.tags.c.name_key)
        ).scalars())
        draft = CaseDraft(**{field: row[field] for field in CaseDraft.__dataclass_fields__ if field != "tags"}, tags=tags)
        return CaseDetail(draft=draft, **{field: row[field] for field in CaseDetail.__dataclass_fields__ if field != "draft"})

    def _require_current(self, connection: Connection, current: CaseDetail) -> CaseDetail:
        before = self._detail(connection, current.id)
        if before.row_version != current.row_version:
            raise ManagerError("Hồ sơ đã thay đổi. Hãy mở lại trước khi lưu.")
        return before

    @staticmethod
    def _require_active(current: CaseDetail) -> None:
        if current.archived_at is not None:
            raise ManagerError("Hãy khôi phục hiển thị trước khi chỉnh sửa hồ sơ.")

    def _update(self, connection: Connection, before: CaseDetail, **values) -> None:
        connection.execute(self.cases.update().where(self.cases.c.id == before.id).values(
            row_version=before.row_version + 1, **values
        ))

    def _write_tags(self, connection: Connection, case_id: str, tags: tuple[str, ...]) -> None:
        connection.execute(self.case_tags.delete().where(self.case_tags.c.case_id == case_id))
        for name in tags:
            key = identity_key(name)
            tag_id = connection.execute(select(self.tags.c.id).where(self.tags.c.name_key == key)).scalar_one_or_none()
            if tag_id is None:
                tag_id = str(uuid4())
                connection.execute(self.tags.insert().values(id=tag_id, name=name, name_key=key, search_name=search_key(name)))
            connection.execute(self.case_tags.insert().values(case_id=case_id, tag_id=tag_id))

    def _event(self, connection: Connection, case_id: str, kind: str, when: date, recorded: str, detail: str) -> None:
        connection.execute(self.timeline.insert().values(
            case_id=case_id, actor_id=self.actor, kind=kind, occurred_on=when, recorded_at=recorded, detail=detail
        ))

    @staticmethod
    def _search_text(draft: CaseDraft, status: str) -> str:
        return search_key(" ".join((draft.code, draft.filing_number, draft.title, STATUSES[status])))

    @staticmethod
    def _assignment(draft: CaseDraft) -> str:
        return f"Người phụ trách: {display_value(draft.owner)}\nĐơn vị: {display_value(draft.unit)}"

    @staticmethod
    def _changes(before: CaseDetail, after: CaseDraft, type_name: str) -> str:
        lines = []
        for field, label in FIELD_LABELS.items():
            old, new = getattr(before.draft, field), getattr(after, field)
            if field == "tags" and {identity_key(tag) for tag in old} == {identity_key(tag) for tag in new}:
                continue
            if old == new:
                continue
            if field == "type_id":
                old, new = before.type_name, type_name
            elif field == "priority":
                old, new = PRIORITIES[old], PRIORITIES[new]
            lines.append(f"{label}: {display_value(old)} → {display_value(new)}")
        return "\n".join(lines)
