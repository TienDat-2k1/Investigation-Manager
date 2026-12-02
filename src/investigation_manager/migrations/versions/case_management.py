import sqlalchemy as sa
from alembic import op

revision = "0002_case_management"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    types = op.create_table(
        "case_types",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_key", sa.String(), nullable=False, unique=True),
        sa.Column("search_name", sa.String(), nullable=False),
        sa.Column("report_group", sa.String(), nullable=False),
        sa.Column("enabled", sa.Boolean(create_constraint=True), nullable=False),
        sa.CheckConstraint("report_group IN ('source', 'criminal', 'other')"),
    )
    op.bulk_insert(types, [
        {"id": kind, "name": name, "name_key": name.casefold(), "search_name": search,
         "report_group": group, "enabled": True}
        for kind, name, search, group in (
            ("denunciation", "Tố giác về tội phạm", "to giac ve toi pham", "source"),
            ("crime_report", "Tin báo về tội phạm", "tin bao ve toi pham", "source"),
            ("prosecution_request", "Kiến nghị khởi tố", "kien nghi khoi to", "source"),
            ("criminal_case", "Vụ án hình sự", "vu an hinh su", "criminal"),
            ("verification", "Vụ việc xác minh", "vu viec xac minh", "other"),
            ("other", "Nhiệm vụ khác", "nhiem vu khac", "other"),
        )
    ])
    op.create_table(
        "cases",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("code", sa.String(60), nullable=False),
        sa.Column("code_key", sa.String(), nullable=False, unique=True),
        sa.Column("filing_number", sa.String(100), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("type_id", sa.String(), sa.ForeignKey("case_types.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("assigned_on", sa.Date()),
        sa.Column("owner", sa.String(120), nullable=False),
        sa.Column("unit", sa.String(120), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("pinned", sa.Boolean(create_constraint=True), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("closed_on", sa.Date()),
        sa.Column("archived_at", sa.String()),
        sa.Column("row_version", sa.Integer(), nullable=False),
        sa.Column("search_text", sa.Text(), nullable=False),
        sa.CheckConstraint("status IN ('received', 'active', 'suspended', 'closed')"),
        sa.CheckConstraint("priority BETWEEN 1 AND 3"),
        sa.CheckConstraint("row_version >= 1"),
        sa.CheckConstraint("assigned_on IS NULL OR assigned_on >= received_on"),
        sa.CheckConstraint("(status = 'closed') = (closed_on IS NOT NULL)"),
        sa.CheckConstraint("closed_on IS NULL OR closed_on >= received_on"),
    )
    op.create_index("ix_cases_status_type", "cases", ["archived_at", "status", "type_id"])
    op.create_index("ix_cases_type_id", "cases", ["type_id"])
    op.create_index("ix_cases_rank", "cases", ["pinned", "priority", "updated_at", "id"])
    op.create_table(
        "tags",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("name_key", sa.String(), nullable=False, unique=True),
        sa.Column("search_name", sa.String(), nullable=False),
    )
    op.create_table(
        "case_tags",
        sa.Column("case_id", sa.String(), sa.ForeignKey("cases.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("tag_id", sa.String(), sa.ForeignKey("tags.id", ondelete="RESTRICT"), primary_key=True),
    )
    op.create_index("ix_case_tags_tag_id", "case_tags", ["tag_id"])
    op.create_table(
        "timeline_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_id", sa.String(), sa.ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_id", sa.String(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("recorded_at", sa.String(), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
    )
    op.create_index("ix_timeline_case_sequence", "timeline_events", ["case_id", "id"])
    op.create_table(
        "case_status_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_id", sa.String(), sa.ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_id", sa.String(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("from_status", sa.String(), nullable=False),
        sa.Column("to_status", sa.String(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("recorded_at", sa.String(), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
    )
    op.create_index("ix_case_status_case_sequence", "case_status_history", ["case_id", "id"])


def downgrade() -> None:
    raise RuntimeError("Use a verified backup to return to an earlier schema.")
