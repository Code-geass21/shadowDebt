"""Drop legacy triggers, backfill closed_at, rebuild summary views

Revision ID: 002_apply_009_views
Revises: 001_baseline_inr
Create Date: 2026-12-07
"""
from alembic import op

revision = "002_apply_009_views"
down_revision = "001_baseline_inr"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_recalc_on_payment_insert ON payments;")
    op.execute("DROP TRIGGER IF EXISTS trg_recalc_on_payment_update ON payments;")
    op.execute("DROP TRIGGER IF EXISTS trg_recalc_on_payment_delete ON payments;")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_payments ON payments;")
    op.execute("DROP FUNCTION IF EXISTS recalculate_loan_totals();")
    op.execute("DROP FUNCTION IF EXISTS audit_payment_changes();")

    op.execute("ALTER TABLE loans ADD COLUMN IF NOT EXISTS closed_at DATE;")
    op.execute("""
        UPDATE loans
        SET closed_at = updated_at::date
        WHERE status IN ('defaulted', 'cancelled') AND closed_at IS NULL;
    """)

    op.execute("ALTER TABLE loans ALTER COLUMN currency SET DEFAULT 'INR';")
    op.execute("ALTER TABLE loans ALTER COLUMN interest_period SET DEFAULT 'yearly';")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE;")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1;")

    op.execute("DROP VIEW IF EXISTS v_dashboard_summary CASCADE;")
    op.execute("""
        CREATE VIEW v_dashboard_summary AS
        SELECT
            COUNT(*) FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')) AS active_lent_count,
            COUNT(*) FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')) AS active_borrowed_count,
            COUNT(*) FILTER (WHERE status = 'overdue')                                                           AS overdue_count,
            COUNT(*) FILTER (WHERE status = 'settled')                                                           AS settled_count,
            COALESCE(SUM(balance_due) FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')), 0) AS total_receivable,
            COALESCE(SUM(balance_due) FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')), 0) AS total_payable
        FROM loans;
    """)

    op.execute("DROP VIEW IF EXISTS v_loan_summary CASCADE;")
    op.execute("""
        CREATE VIEW v_loan_summary AS
        SELECT
            l.id, l.direction, l.status, l.currency, l.principal,
            l.interest_rate, l.interest_type, l.interest_period,
            l.tenure_months, l.emi_amount, l.day_count_method, l.institution_type,
            l.total_paid, l.total_interest, l.balance_due,
            l.date_issued, l.emi_start_date, l.due_date, l.closed_at, l.purpose, l.notes,
            p.id AS person_id, p.full_name AS person_name, p.nickname AS person_nickname,
            p.phone AS person_phone, p.relationship AS person_relationship,
            CASE
                WHEN l.due_date IS NOT NULL AND l.due_date < CURRENT_DATE AND l.status NOT IN ('settled','cancelled','defaulted')
                THEN (CURRENT_DATE - l.due_date)
                ELSE NULL
            END AS days_overdue,
            CASE
                WHEN l.due_date IS NOT NULL AND l.due_date >= CURRENT_DATE AND l.status NOT IN ('settled','cancelled','defaulted')
                THEN (l.due_date - CURRENT_DATE)
                ELSE NULL
            END AS days_until_due
        FROM loans l
        JOIN persons p ON l.person_id = p.id;
    """)


def downgrade() -> None:
    pass
