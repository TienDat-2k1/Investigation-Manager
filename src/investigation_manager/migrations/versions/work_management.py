from alembic import op

revision = "0004_work_management"
down_revision = "0003_deadline_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
            title TEXT NOT NULL, details TEXT NOT NULL, owner TEXT NOT NULL,
            starts_on TEXT, due_on TEXT, priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 3),
            status TEXT NOT NULL CHECK(status IN ('new','active','waiting','paused','done','cancelled')),
            outcome TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL, completed_on TEXT,
            created_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
            CHECK(starts_on IS NULL OR due_on IS NULL OR starts_on <= due_on),
            CHECK((status='done') = (completed_on IS NOT NULL))
        )
    """)
    op.execute("CREATE INDEX ix_tasks_case_due ON tasks(case_id,due_on,id)")
    op.execute("CREATE INDEX ix_tasks_due ON tasks(due_on,id)")
    op.execute("""
        CREATE TABLE task_checklists (
            id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES tasks(id),
            label TEXT NOT NULL, checked INTEGER NOT NULL DEFAULT 0 CHECK(checked IN (0,1))
        )
    """)
    op.execute("CREATE INDEX ix_checklist_task ON task_checklists(task_id,id)")
    op.execute("""
        CREATE TABLE task_dependencies (
            task_id INTEGER NOT NULL REFERENCES tasks(id), requires_id INTEGER NOT NULL REFERENCES tasks(id),
            PRIMARY KEY(task_id,requires_id), CHECK(task_id <> requires_id)
        )
    """)
    op.execute("""
        CREATE TABLE task_templates (
            id INTEGER PRIMARY KEY, case_type_id TEXT NOT NULL REFERENCES case_types(id),
            title TEXT NOT NULL, checklist TEXT NOT NULL, UNIQUE(case_type_id,title)
        )
    """)
    op.execute("""
        CREATE TABLE pending_results (
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
            title TEXT NOT NULL, agency TEXT NOT NULL, document_no TEXT NOT NULL,
            sent_on TEXT NOT NULL, required_on TEXT, expected_on TEXT, follow_on TEXT,
            deadline_id INTEGER REFERENCES deadlines(id), state TEXT NOT NULL CHECK(state IN ('waiting','received','cancelled')),
            received_on TEXT, outcome TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1,
            CHECK(required_on IS NULL OR required_on >= sent_on),
            CHECK(expected_on IS NULL OR expected_on >= sent_on),
            CHECK(follow_on IS NULL OR follow_on >= sent_on),
            CHECK((state='received') = (received_on IS NOT NULL)),
            CHECK(received_on IS NULL OR received_on >= sent_on)
        )
    """)
    op.execute("CREATE INDEX ix_results_follow ON pending_results(state,follow_on,id)")
    op.execute("CREATE INDEX ix_results_case ON pending_results(case_id,id)")
    op.execute("""
        CREATE TABLE follow_up_history (
            id INTEGER PRIMARY KEY, result_id INTEGER NOT NULL REFERENCES pending_results(id),
            occurred_on TEXT NOT NULL, note TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id),
            recorded_at TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX ix_follow_up_result ON follow_up_history(result_id,id)")
    op.execute("""
        CREATE TABLE calendar_events (
            id INTEGER PRIMARY KEY, case_id TEXT REFERENCES cases(id), title TEXT NOT NULL,
            starts_on TEXT NOT NULL, start_time TEXT NOT NULL,
            repeat TEXT NOT NULL CHECK(repeat IN ('none','daily','weekly','monthly')),
            until_on TEXT, version INTEGER NOT NULL DEFAULT 1, cancelled INTEGER NOT NULL DEFAULT 0,
            CHECK(until_on IS NULL OR until_on >= starts_on), CHECK(cancelled IN (0,1))
        )
    """)
    op.execute("CREATE INDEX ix_calendar_case_start ON calendar_events(case_id,starts_on,id)")
    op.execute("CREATE INDEX ix_calendar_start ON calendar_events(starts_on,id)")
    op.execute("""
        CREATE TABLE calendar_overrides (
            event_id INTEGER NOT NULL REFERENCES calendar_events(id), original_on TEXT NOT NULL,
            moved_on TEXT, start_time TEXT, title TEXT, cancelled INTEGER NOT NULL CHECK(cancelled IN (0,1)),
            PRIMARY KEY(event_id,original_on)
        )
    """)
    op.execute("CREATE INDEX ix_calendar_moved ON calendar_overrides(moved_on,event_id)")
    op.execute("ALTER TABLE timeline_events ADD COLUMN corrects_id INTEGER REFERENCES timeline_events(id)")
    op.execute("CREATE INDEX ix_timeline_case_day ON timeline_events(case_id,occurred_on,id)")


def downgrade() -> None:
    raise RuntimeError("Use a verified backup to return to an earlier schema.")
