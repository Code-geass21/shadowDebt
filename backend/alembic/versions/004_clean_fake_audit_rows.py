"""Remove fake legacy payment_updated audit rows (old == new)

Revision ID: 004_clean_fake_audits
Revises: 003_batch2_sec_fees
Create Date: 2026-12-13
"""
from alembic import op

revision = "004_clean_fake_audits"
down_revision = "003_batch2_sec_fees"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DELETE FROM audit_log
        WHERE action = 'payment_updated'
          AND description ~ '^Payment updated: ([0-9.]+) (→|->) \\1$';
    """)


def downgrade() -> None:
    pass
