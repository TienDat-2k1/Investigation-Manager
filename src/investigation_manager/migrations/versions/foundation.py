import sqlalchemy as sa
from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users", sa.Column("id", sa.String(), primary_key=True),
        sa.Column("role", sa.String(), nullable=False, unique=True),
        sa.CheckConstraint("role = 'operator'"),
    )
    op.create_table(
        "settings", sa.Column("key", sa.String(), primary_key=True),
        sa.Column("value", sa.String(), nullable=False),
    )
    op.create_table(
        "audit_logs", sa.Column("id", sa.String(), primary_key=True),
        sa.Column("actor_id", sa.String(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("occurred_at", sa.String(), nullable=False),
    )
    op.create_index("ix_audit_occurred_at", "audit_logs", ["occurred_at"])
    op.create_table(
        "backup_history", sa.Column("id", sa.String(), primary_key=True),
        sa.Column("verified_at", sa.String(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("Use a verified backup to return to an earlier schema.")
