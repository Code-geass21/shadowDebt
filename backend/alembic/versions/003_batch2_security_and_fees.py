"""Add login_attempts table and payments.fee_component

Revision ID: 003_batch2_sec_fees
Revises: 002_apply_009_views
Create Date: 2026-12-07
"""
from alembic import op

revision = "003_batch2_sec_fees"
down_revision = "002_apply_009_views"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS "
        "fee_component NUMERIC(15,2) NOT NULL DEFAULT 0;"
    )
    op.execute("""
        CREATE TABLE IF NOT EXISTS login_attempts (
            id BIGSERIAL PRIMARY KEY,
            ip_address VARCHAR(64) NOT NULL,
            attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_login_attempts_ip_time
        ON login_attempts (ip_address, attempted_at DESC);
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS login_attempts;")
    op.execute("ALTER TABLE payments DROP COLUMN IF EXISTS fee_component;")
