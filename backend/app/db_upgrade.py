"""Small, safe database upgrades run at start-up (after create_all).

create_all only creates missing tables; it never adds a column or an enum value to a table that already exists.
These statements bring an existing database (created by an earlier FilerFlow version) up to date. Every statement
is 'IF NOT EXISTS', so running it again does nothing. (Alembic migrations can replace this later.)
"""
import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

log = logging.getLogger("filerflow")

# M4 tax rules: check-and-approve workflow (Dec 2026)
STATEMENTS = [
    "ALTER TYPE rule_set_status ADD VALUE IF NOT EXISTS 'SUBMITTED' BEFORE 'APPROVED'",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS created_by UUID REFERENCES users(user_id)",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS submitted_by UUID REFERENCES users(user_id)",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS submitted_at TIMESTAMPTZ",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS approved_by UUID REFERENCES users(user_id)",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS change_note TEXT",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS checker_note TEXT",
    "ALTER TABLE tax_rule_sets ADD COLUMN IF NOT EXISTS retired_at TIMESTAMPTZ",
]


def upgrade(engine: Engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    # ALTER TYPE ... ADD VALUE must not run inside a transaction block on older PostgreSQL, so use autocommit.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        for sql in STATEMENTS:
            try:
                c.execute(text(sql))
            except Exception as e:  # keep starting; the log says what failed
                log.error("Database upgrade step failed (%s): %s", sql, e)
