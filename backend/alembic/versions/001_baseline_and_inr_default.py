"""Baseline sync + default loans.currency to INR

Revision ID: 001_baseline_inr
Revises:
Create Date: 2026-12-06
"""
from alembic import op

revision = "001_baseline_inr"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE loans ALTER COLUMN currency SET DEFAULT 'INR';")
    op.execute("ALTER TABLE loans ALTER COLUMN interest_period SET DEFAULT 'yearly';")
    op.execute("ALTER TABLE loans ADD COLUMN IF NOT EXISTS closed_at DATE;")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE;")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1;")


def downgrade() -> None:
    # Keep INR default; baseline revision is intentionally non-destructive
    pass
