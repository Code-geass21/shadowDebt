-- Migration 009: Remove conflicting legacy payment triggers, add closed_at, default yearly period

DROP TRIGGER IF EXISTS trg_recalc_on_payment_insert ON payments;
DROP TRIGGER IF EXISTS trg_recalc_on_payment_update ON payments;
DROP TRIGGER IF EXISTS trg_recalc_on_payment_delete ON payments;
DROP TRIGGER IF EXISTS trg_audit_payments ON payments;
DROP FUNCTION IF EXISTS recalculate_loan_totals();
DROP FUNCTION IF EXISTS audit_payment_changes();

ALTER TABLE loans ADD COLUMN IF NOT EXISTS closed_at DATE;
UPDATE loans
SET closed_at = updated_at::date
WHERE status IN ('defaulted', 'cancelled') AND closed_at IS NULL;

ALTER TABLE loans ALTER COLUMN interest_period SET DEFAULT 'yearly';

DROP VIEW IF EXISTS v_loan_summary CASCADE;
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
