import csv
import io
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.loan import Loan
from app.models.payment import Payment

router = APIRouter()

FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def _safe_csv_cell(val):
    if isinstance(val, str) and val:
        if val[0] in FORMULA_TRIGGERS or val.lstrip()[:1] in ("=", "+", "-", "@"):
            return f"'{val}"
    return val


def _safe_row(values):
    return [_safe_csv_cell(v) for v in values]


# ── Export all loans to CSV ───────────────────
@router.get("/loans/csv")
def export_loans_csv(db: Session = Depends(get_db)):
    rows = db.execute(text("SELECT * FROM v_loan_summary ORDER BY date_issued DESC")).mappings().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Person", "Direction", "Principal", "Currency", "Interest Rate",
        "Interest Type", "Period", "Date Issued", "Due Date", "Status",
        "Total Paid", "Total Interest", "Balance Due", "Purpose", "Days Overdue",
    ])
    for r in rows:
        writer.writerow(_safe_row([
            r["person_name"], r["direction"], r["principal"], r["currency"],
            r["interest_rate"], r["interest_type"], r["interest_period"],
            r["date_issued"], r["due_date"], r["status"],
            r["total_paid"], r["total_interest"], r["balance_due"],
            r["purpose"] or "", r["days_overdue"] or 0,
        ]))

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=loans_export.csv"},
    )


# ── Export payments for a loan to CSV ────────
@router.get("/loans/{loan_id}/payments/csv")
def export_payments_csv(loan_id: UUID, db: Session = Depends(get_db)):
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    if not loan:
        return PlainTextResponse("Loan not found", status_code=404)

    payments = (
        db.query(Payment)
        .filter(Payment.loan_id == loan_id)
        .order_by(Payment.payment_date)
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Amount", "Currency", "Method", "Reference", "Notes"])
    for p in payments:
        method_str = p.method.value if hasattr(p.method, "value") else str(p.method)
        writer.writerow(_safe_row([
            p.payment_date, p.amount, loan.currency,
            method_str, p.reference or "", p.notes or "",
        ]))

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=payments_{loan_id}.csv"},
    )
