from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from dateutil.relativedelta import relativedelta
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings

ZERO = Decimal("0.00")
Q2 = Decimal("0.01")


def get_lending_trends(
    db: Session, months: int = 18, currency: Optional[str] = None
) -> list:
    """
    Returns month-end running outstanding principal (lent vs borrowed)
    plus cumulative lifetime loss from defaulted lent loans.
    """
    target_currency = (currency or settings.DEFAULT_CURRENCY).upper()
    today = date.today()
    start_month = today.replace(day=1) - relativedelta(months=months - 1)

    loans = (
        db.execute(
            text("""
        SELECT
            id,
            direction,
            status,
            principal,
            balance_due,
            date_issued,
            COALESCE(closed_at, updated_at::date) AS effective_closed_at
        FROM loans
        WHERE status != 'cancelled'
          AND currency = :currency
    """),
            {"currency": target_currency},
        )
        .mappings()
        .all()
    )

    payments = (
        db.execute(
            text("""
        SELECT p.loan_id, p.payment_date, p.principal_component
        FROM payments p
        JOIN loans l ON l.id = p.loan_id
        WHERE l.status != 'cancelled'
          AND l.currency = :currency
    """),
            {"currency": target_currency},
        )
        .mappings()
        .all()
    )

    payments_by_loan = {}
    for p in payments:
        payments_by_loan.setdefault(p["loan_id"], []).append(p)

    result = []
    cursor = start_month

    for _ in range(months):
        next_month = cursor + relativedelta(months=1)
        month_end = next_month - timedelta(days=1)

        issued_lent = ZERO
        issued_borrowed = ZERO
        outstanding_lent = ZERO
        outstanding_borrowed = ZERO
        cumulative_lost = ZERO

        for l in loans:
            if l["date_issued"] > month_end:
                continue

            l_principal = Decimal(str(l["principal"] or 0))
            if cursor <= l["date_issued"] <= month_end:
                if l["direction"] == "lent":
                    issued_lent += l_principal
                else:
                    issued_borrowed += l_principal

            # Once defaulted, move out of active exposure and into permanent lifetime loss
            if l["status"] == "defaulted" and l["effective_closed_at"] <= month_end:
                if l["direction"] == "lent":
                    cumulative_lost += Decimal(str(l["balance_due"] or 0))
                continue

            loan_pays = payments_by_loan.get(l["id"], [])
            prin_paid = sum(
                (Decimal(str(p["principal_component"] or 0)) for p in loan_pays if p["payment_date"] <= month_end),
                ZERO,
            )
            rem_principal = max(ZERO, l_principal - prin_paid)

            if l["status"] == "settled":
                last_pay = max((p["payment_date"] for p in loan_pays), default=None)
                if last_pay and last_pay <= month_end:
                    rem_principal = ZERO

            if l["direction"] == "lent":
                outstanding_lent += rem_principal
            else:
                outstanding_borrowed += rem_principal

        result.append({
            "month": cursor.strftime("%b %Y"),
            "currency": target_currency,
            "lent": float(issued_lent.quantize(Q2, rounding=ROUND_HALF_UP)),
            "borrowed": float(issued_borrowed.quantize(Q2, rounding=ROUND_HALF_UP)),
            "outstanding_lent": float(outstanding_lent.quantize(Q2, rounding=ROUND_HALF_UP)),
            "outstanding_borrowed": float(outstanding_borrowed.quantize(Q2, rounding=ROUND_HALF_UP)),
            "cumulative_lost": float(cumulative_lost.quantize(Q2, rounding=ROUND_HALF_UP)),
        })
        cursor = next_month

    return result
