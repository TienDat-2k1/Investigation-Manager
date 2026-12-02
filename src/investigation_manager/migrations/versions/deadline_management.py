from alembic import op

revision = "0003_deadline_management"
down_revision = "0002_case_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE legal_rule_versions (
            id INTEGER PRIMARY KEY, code TEXT NOT NULL, version INTEGER NOT NULL,
            name TEXT NOT NULL, case_type_id TEXT NOT NULL REFERENCES case_types(id),
            trigger_name TEXT NOT NULL, category TEXT NOT NULL CHECK(category IN ('legal','internal','reminder')),
            unit TEXT NOT NULL CHECK(unit IN ('hours','days','months','years')),
            amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 10000),
            policy TEXT NOT NULL CHECK(policy IN ('strict','clamp')),
            source TEXT NOT NULL, effective_from TEXT NOT NULL, effective_to TEXT,
            state TEXT NOT NULL CHECK(state IN ('draft','verified','revoked')),
            verified_by TEXT REFERENCES users(id), verified_at TEXT, verification TEXT,
            UNIQUE(code, version), CHECK(effective_to IS NULL OR effective_from < effective_to)
        )
    """)
    op.execute("CREATE INDEX ix_deadline_rule_match ON legal_rule_versions(case_type_id, category, trigger_name, state)")
    op.execute("""
        CREATE TABLE deadlines (
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
            title TEXT NOT NULL, category TEXT NOT NULL CHECK(category IN ('legal','internal','reminder')),
            state TEXT NOT NULL CHECK(state IN ('open','completed','cancelled')),
            current_version INTEGER,
            FOREIGN KEY (id, current_version) REFERENCES deadline_versions(deadline_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_deadline_cases ON deadlines(case_id, id)")
    op.execute("""
        CREATE TABLE deadline_versions (
            id INTEGER PRIMARY KEY, deadline_id INTEGER NOT NULL REFERENCES deadlines(id),
            base_version INTEGER REFERENCES deadline_versions(id),
            kind TEXT NOT NULL CHECK(kind IN ('initial','extension','adjustment')),
            basis TEXT NOT NULL, trigger_name TEXT NOT NULL, rule_id INTEGER REFERENCES legal_rule_versions(id),
            start_at INTEGER, end_at INTEGER NOT NULL, proposed_at INTEGER NOT NULL,
            proposed_by TEXT NOT NULL REFERENCES users(id),
            confirmed_at INTEGER, confirmed_by TEXT REFERENCES users(id),
            discarded_at INTEGER, UNIQUE(deadline_id, id),
            CHECK(start_at IS NULL OR start_at <= end_at)
        )
    """)
    op.execute("CREATE INDEX ix_deadline_versions_end ON deadline_versions(end_at, id)")
    op.execute("""
        CREATE UNIQUE INDEX ix_deadline_pending ON deadline_versions(deadline_id)
        WHERE confirmed_at IS NULL AND discarded_at IS NULL
    """)
    op.execute("""
        CREATE TABLE deadline_events (
            id INTEGER PRIMARY KEY, deadline_id INTEGER NOT NULL REFERENCES deadlines(id),
            actor_id TEXT NOT NULL REFERENCES users(id), action TEXT NOT NULL,
            occurred_at INTEGER NOT NULL, detail TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX ix_deadline_events ON deadline_events(deadline_id, id)")
    op.execute("""
        CREATE TABLE deadline_alerts (
            id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL REFERENCES deadline_versions(id),
            offset_minutes INTEGER NOT NULL, occurrence_at INTEGER NOT NULL, observed_at INTEGER NOT NULL,
            read_at INTEGER, resolved_at INTEGER, snoozed_until INTEGER, superseded_at INTEGER,
            UNIQUE(version_id, offset_minutes)
        )
    """)
    op.execute("CREATE INDEX ix_deadline_alerts_version ON deadline_alerts(version_id, id)")


def downgrade() -> None:
    raise RuntimeError("Use a verified backup to return to an earlier schema.")
