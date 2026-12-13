from datetime import date
from decimal import Decimal
import io
import os
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from fpdf import FPDF
import openpyxl
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.alert import Alert
from app.models.attachment import AttachmentParent
from app.models.audit_log import AuditLog
from app.models.loan import LoanStatus
from app.schemas.alert import AlertResponse
from app.schemas.attachment import AttachmentResponse
from app.schemas.loan import LoanCreate, LoanPrecloseRequest, LoanResponse, LoanUpdate
from app.schemas.payment import PaymentResponse
from app.services import attachment_service, loan_fee_service, loan_service, payment_service
from app.utils.finance import generate_emi_schedule

router = APIRouter()


@router.get("/", response_model=List[dict])
def list_loans(
    direction: Optional[str] = Query(None),
    status: Optional[List[str]] = Query(None),
    person_id: Optional[UUID] = Query(None),
    currency: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    statuses = None
    if status:
        valid = {s.value for s in LoanStatus}
        parsed = [
            item.strip().lower()
            for raw in status
            for item in raw.split(",")
            if item.strip()
        ]
        invalid = [s for s in parsed if s not in valid]
        if invalid:
            raise HTTPException(
                status_code=422, detail=f"Invalid loan status: {', '.join(invalid)}"
            )
        statuses = parsed or None

    return loan_service.get_all(db, direction, statuses, person_id, currency)


@router.get("/overdue", response_model=List[dict])
def list_overdue(db: Session = Depends(get_db)):
    return loan_service.get_overdue(db)


@router.get("/due-soon", response_model=List[dict])
def list_due_soon(
    days: int = Query(7),
    db: Session = Depends(get_db),
):
    return loan_service.get_due_soon(db, days)


@router.get("/{loan_id}", response_model=dict)
def get_loan(loan_id: UUID, db: Session = Depends(get_db)):
    result = loan_service.get_summary_by_id(db, loan_id)
    if not result:
        raise HTTPException(status_code=404, detail="Loan not found")
    return result


@router.get("/{loan_id}/schedule")
def get_loan_schedule(loan_id: UUID, db: Session = Depends(get_db)):
    loan = loan_service.get_by_id(db, loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    if not loan.tenure_months or not loan.emi_amount:
        return {"annual_rate": 0, "emi_amount": None, "schedule": []}

    fees = loan_fee_service.get_by_loan(db, loan_id)
    upfront = sum(
        (Decimal(str(f.amount)) + Decimal(str(f.tax_amount or 0)))
        for f in fees
        if f.status != "waived"
    )
    return generate_emi_schedule(
        principal=Decimal(str(loan.principal)),
        entered_rate=Decimal(str(loan.interest_rate)),
        interest_period=loan.interest_period.value,
        tenure_months=int(loan.tenure_months),
        start_date=loan.emi_start_date or loan.date_issued,
        emi_amount=Decimal(str(loan.emi_amount)),
        upfront_fees=upfront,
    )


@router.get("/{loan_id}/preclose-quote")
def preclose_quote(
    loan_id: UUID,
    settlement_date: date = Query(...),
    penalty: Decimal = Query(Decimal("0"), ge=0),
    tax_rate: Decimal = Query(Decimal("0"), ge=0, le=100),
    db: Session = Depends(get_db),
):
    return loan_service.get_preclose_quote(db, loan_id, settlement_date, penalty, tax_rate)


@router.post("/{loan_id}/preclose", response_model=dict)
def preclose_loan(
    loan_id: UUID,
    data: LoanPrecloseRequest,
    db: Session = Depends(get_db),
):
    return loan_service.preclose(db, loan_id, data)


@router.post("/", response_model=LoanResponse, status_code=201)
def create_loan(data: LoanCreate, db: Session = Depends(get_db)):
    loan = loan_service.create(db, data)
    return loan_service.get_summary_by_id(db, loan.id) or loan


@router.patch("/{loan_id}", response_model=LoanResponse)
def update_loan(loan_id: UUID, data: LoanUpdate, db: Session = Depends(get_db)):
    result = loan_service.update(db, loan_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="Loan not found")
    return result


@router.delete("/{loan_id}", status_code=204)
def delete_loan(loan_id: UUID, db: Session = Depends(get_db)):
    success = loan_service.delete(db, loan_id)
    if not success:
        raise HTTPException(status_code=404, detail="Loan not found")


@router.post("/{loan_id}/cancel", response_model=LoanResponse)
def cancel_loan(loan_id: UUID, db: Session = Depends(get_db)):
    result = loan_service.cancel(db, loan_id)
    if not result:
        raise HTTPException(status_code=404, detail="Loan not found")
    return result


@router.post("/{loan_id}/write-off", response_model=LoanResponse)
def write_off_loan(loan_id: UUID, db: Session = Depends(get_db)):
    result = loan_service.write_off(db, loan_id)
    if not result:
        raise HTTPException(status_code=404, detail="Loan not found")
    return result


@router.get("/{loan_id}/payments", response_model=List[PaymentResponse])
def get_loan_payments(loan_id: UUID, db: Session = Depends(get_db)):
    return payment_service.get_by_loan(db, loan_id)


@router.get("/{loan_id}/attachments", response_model=List[AttachmentResponse])
def get_loan_attachments(loan_id: UUID, db: Session = Depends(get_db)):
    return attachment_service.get_by_parent(db, loan_id, AttachmentParent.loan)


@router.get("/{loan_id}/alerts", response_model=List[AlertResponse])
def get_loan_alerts(loan_id: UUID, db: Session = Depends(get_db)):
    loan = loan_service.get_by_id(db, loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    return (
        db.query(Alert)
        .filter(
            Alert.loan_id == loan_id,
            Alert.is_dismissed == False,
        )
        .order_by(Alert.trigger_date.desc())
        .all()
    )


@router.get("/{loan_id}/interest", response_model=List[dict])
def get_loan_interest(loan_id: UUID, db: Session = Depends(get_db)):
    rows = (
        db.execute(
            text(
                "SELECT period_start, period_end, opening_balance, "
                "interest_accrued, closing_balance, calc_type, rate_applied "
                "FROM interest_ledger WHERE loan_id = :loan_id ORDER BY period_start"
            ),
            {"loan_id": str(loan_id)},
        )
        .mappings()
        .all()
    )
    return [
        {
            "period_start": str(e["period_start"]),
            "period_end": str(e["period_end"]),
            "opening_balance": float(e["opening_balance"]),
            "interest_accrued": float(e["interest_accrued"]),
            "closing_balance": float(e["closing_balance"]),
            "calc_type": str(e["calc_type"]),
            "rate_applied": float(e["rate_applied"]),
        }
        for e in rows
    ]


@router.get("/{loan_id}/audit", response_model=List[dict])
def get_loan_audit(loan_id: UUID, db: Session = Depends(get_db)):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.loan_id == loan_id)
        .order_by(AuditLog.changed_at.desc())
        .all()
    )

    clean_logs = []
    for l in logs:
        if (l.action == "updated" or l.action == "Updated") and not l.description:
            continue

        clean_logs.append({
            "action": l.action,
            "changed_field": l.changed_field,
            "old_value": l.old_value,
            "new_value": l.new_value,
            "description": l.description,
            "changed_at": l.changed_at,
        })

    return clean_logs


@router.get("/{loan_id}/statement/download")
def download_statement(loan_id: UUID, format: str = "txt", db: Session = Depends(get_db)):
    loan = loan_service.get_summary_by_id(db, loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")

    payments = payment_service.get_by_loan(db, loan_id)
    fees = loan_fee_service.get_by_loan(db, loan_id)

    audit_entry = AuditLog(
        loan_id=loan_id,
        action="Statement Exported",
        description=f"User downloaded the loan statement in {format.upper()} format.",
    )
    db.add(audit_entry)
    db.commit()

    currency = loan.get("currency", "USD")
    rate = loan.get("interest_rate", 0)
    period = loan.get("interest_period", "monthly")
    rate_str = f"{rate}% ({period})" if rate and float(rate) > 0 else "0%"

    direction = loan.get("direction", "lent")
    party_role = "Borrower" if direction == "lent" else "Lender"
    direction_text = (
        "Money Lent (They owe me)" if direction == "lent" else "Money Borrowed (I owe them)"
    )

    total_principal_paid = sum(float(p.principal_component or 0) for p in payments)
    total_interest_paid = sum(float(p.interest_component or 0) for p in payments)
    total_tax_paid = (
        sum(float(p.tax_amount or 0) for p in payments)
        + sum(float(f.tax_amount or 0) for f in fees if f.status != "waived")
    )

    summary_data = [
        ["Loan ID:", str(loan.get("id", loan_id))],
        [f"Party ({party_role}):", str(loan.get("person_name", "Unknown"))],
        ["Direction:", direction_text],
        ["Date Issued:", str(loan.get("date_issued", "N/A"))],
        ["Purpose:", str(loan.get("purpose") or "N/A")],
        ["Original Principal:", f"{currency} {float(loan.get('principal', 0)):.2f}"],
        ["Interest Rate:", rate_str],
        ["Total Principal Paid:", f"{currency} {total_principal_paid:.2f}"],
        ["Total Interest Paid:", f"{currency} {total_interest_paid:.2f}"],
        ["Total Tax/GST Paid:", f"{currency} {total_tax_paid:.2f}"],
        ["Total Cash Paid to Date:", f"{currency} {float(loan.get('total_paid', 0)):.2f}"],
        ["Current Balance Due:", f"{currency} {float(loan.get('balance_due', 0)):.2f}"],
        ["Status:", str(loan.get("status", "unknown")).upper()],
    ]

    headers = ["Date", "Description", "Amount", "Principal Paid", "Interest Paid"]
    rows = []
    for p in payments:
        rows.append([
            str(p.payment_date),
            "Payment Received",
            f"{currency} {p.amount:.2f}",
            f"{currency} {p.principal_component or 0:.2f}",
            f"{currency} {p.interest_component or 0:.2f}",
        ])

    if format == "xlsx":
        from app.api.export import _safe_row

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Loan Statement"

        ws.append(["OFFICIAL LOAN STATEMENT"])
        ws.append([])
        for item in summary_data:
            ws.append(_safe_row(item))

        ws.append([])
        ws.append(["TRANSACTION HISTORY"])
        ws.append(headers)
        for r in rows:
            ws.append(_safe_row(r))

        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)
        return StreamingResponse(
            stream,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=loan_statement.xlsx"},
        )

    elif format == "pdf":
        pdf = FPDF()
        pdf.add_page()

        font_regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        font_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if os.path.exists(font_regular) and os.path.exists(font_bold):
            pdf.add_font("DejaVu", "", font_regular)
            pdf.add_font("DejaVu", "B", font_bold)
            font_family = "DejaVu"
        else:
            font_family = "Helvetica"

        pdf.set_font(font_family, "B", 15)
        pdf.cell(0, 10, text="OFFICIAL LOAN STATEMENT", new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.ln(4)

        for label, val in summary_data:
            pdf.set_font(font_family, "B", 10)
            pdf.cell(52, 7, text=str(label))
            pdf.set_font(font_family, "", 10)
            pdf.cell(0, 7, text=str(val), new_x="LMARGIN", new_y="NEXT")

        pdf.ln(8)
        pdf.set_font(font_family, "B", 11)
        pdf.cell(0, 8, text="TRANSACTION HISTORY", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font(font_family, "B", 9)
        col_widths = [26, 44, 34, 43, 43]
        for i, header in enumerate(headers):
            pdf.cell(col_widths[i], 8, str(header), border=1)
        pdf.ln()

        pdf.set_font(font_family, "", 9)
        for r in rows:
            for i, item in enumerate(r):
                pdf.cell(col_widths[i], 8, str(item), border=1)
            pdf.ln()

        pdf_bytes = bytes(pdf.output())
        stream = io.BytesIO(pdf_bytes)
        return StreamingResponse(
            stream,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=loan_statement.pdf"},
        )

    else:
        stream = io.StringIO()
        stream.write("=========================================\n")
        stream.write("        OFFICIAL LOAN STATEMENT          \n")
        stream.write("=========================================\n\n")

        for label, val in summary_data:
            stream.write(f"{label:<25} {val}\n")

        stream.write("\n-----------------------------------------------------------------\n")
        stream.write(f"{' | '.join(headers)}\n")
        stream.write("-----------------------------------------------------------------\n")
        for r in rows:
            stream.write(f"{' | '.join(r)}\n")

        byte_stream = io.BytesIO(stream.getvalue().encode("utf-8"))
        return StreamingResponse(
            byte_stream,
            media_type="text/plain",
            headers={"Content-Disposition": "attachment; filename=loan_statement.txt"},
        )
