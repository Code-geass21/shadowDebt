import os
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.models.attachment import Attachment, AttachmentParent
from app.models.audit_log import AuditLog
from app.models.loan import DayCountMethod, Loan, LoanStatus
from app.models.loan_fee import FeeStatus, LoanFee
from app.models.payment import Payment, PaymentMethod
from app.models.person import Person
from app.schemas.loan import LoanCreate, LoanPrecloseRequest, LoanUpdate
from app.services.recalculation_service import recalculate_loan_state
from app.utils.files import safe_resolve_upload
from app.utils.finance import calculate_emi, calculate_tax, smart_annualize_rate


def _compute_emi(principal, interest_rate, interest_period, tenure_months) -> Optional[Decimal]:
    if not tenure_months or int(tenure_months) <= 0 or interest_rate is None:
        return None
    period_str = (
        interest_period.value
        if hasattr(interest_period, "value")
        else str(interest_period or "yearly")
    )
    annual_rate = smart_annualize_rate(Decimal(str(interest_rate)), period_str)
    return calculate_emi(Decimal(str(principal)), annual_rate, int(tenure_months))


def get_all(
    db: Session,
    direction: Optional[str] = None,
    status: Optional[List[str] | str] = None,
    person_id: Optional[UUID] = None,
    currency: Optional[str] = None,
) -> List[dict]:
    query = "SELECT * FROM v_loan_summary WHERE 1=1"
    params = {}
    if direction:
        query += " AND direction = :direction"
        params["direction"] = direction
    if status:
        if isinstance(status, str):
            statuses = [s.strip() for s in status.split(",") if s.strip()]
        else:
            statuses = list(status)
        if statuses:
            query += " AND status::text = ANY(:statuses)"
            params["statuses"] = statuses
    if person_id:
        query += " AND person_id = :person_id"
        params["person_id"] = str(person_id)
    if currency:
        query += " AND currency = :currency"
        params["currency"] = currency
    query += " ORDER BY due_date ASC NULLS LAST"
    result = db.execute(text(query), params).mappings().all()
    return [dict(r) for r in result]


def get_by_id(db: Session, loan_id: UUID) -> Optional[Loan]:
    return db.query(Loan).filter(Loan.id == loan_id).first()


def get_summary_by_id(db: Session, loan_id: UUID) -> Optional[dict]:
    result = (
        db.execute(
            text("SELECT * FROM v_loan_summary WHERE id = :id"),
            {"id": str(loan_id)},
        )
        .mappings()
        .first()
    )
    return dict(result) if result else None


def create(db: Session, data: LoanCreate) -> Loan:
    person = db.query(Person).filter(Person.id == data.person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Person not found")

    loan_data = data.model_dump()
    if loan_data.get("institution_type") == "institutional":
        loan_data["day_count_method"] = DayCountMethod.bank_30_360
    else:
        loan_data["day_count_method"] = DayCountMethod.actual_365

    if loan_data.get("emi_amount") is None:
        loan_data["emi_amount"] = _compute_emi(
            loan_data["principal"],
            loan_data.get("interest_rate"),
            loan_data.get("interest_period", "yearly"),
            loan_data.get("tenure_months"),
        )

    loan = Loan(**loan_data)
    loan.balance_due = loan.principal
    db.add(loan)
    db.flush()
    recalculate_loan_state(db, str(loan.id), commit=False)
    db.commit()
    db.refresh(loan)
    return loan


def update(db: Session, loan_id: UUID, data: LoanUpdate) -> Optional[Loan]:
    loan = get_by_id(db, loan_id)
    if not loan:
        return None

    updates = data.model_dump(exclude_unset=True)
    if "currency" in updates and updates["currency"] is not None:
        updates["currency"] = updates["currency"].strip().upper()
        if updates["currency"] != (loan.currency or "").strip().upper():
            has_payments = db.query(Payment.id).filter(Payment.loan_id == loan_id).first() is not None
            has_fees = db.query(LoanFee.id).filter(LoanFee.loan_id == loan_id).first() is not None
            if has_payments or has_fees:
                raise HTTPException(
                    status_code=422,
                    detail="Cannot change loan currency after payments or fees have been recorded",
                )

    changes = []
    for field, new_val in updates.items():
        old_val = getattr(loan, field)
        if str(old_val) != str(new_val):
            clean_name = field.replace("_", " ").title()
            changes.append(f"{clean_name}: {old_val} -> {new_val}")
        setattr(loan, field, new_val)

    if loan.due_date and loan.due_date < loan.date_issued:
        raise HTTPException(status_code=422, detail="due_date cannot be earlier than date_issued")
    if loan.emi_start_date and loan.emi_start_date < loan.date_issued:
        raise HTTPException(
            status_code=422, detail="emi_start_date cannot be earlier than date_issued"
        )

    if "institution_type" in updates and "day_count_method" not in updates:
        loan.day_count_method = (
            DayCountMethod.bank_30_360
            if loan.institution_type == "institutional"
            else DayCountMethod.actual_365
        )

    emi_drivers = {"principal", "interest_rate", "interest_period", "tenure_months"}
    if emi_drivers.intersection(updates.keys()) and "emi_amount" not in updates:
        loan.emi_amount = _compute_emi(
            loan.principal, loan.interest_rate, loan.interest_period, loan.tenure_months
        )

    if changes:
        db.add(
            AuditLog(
                loan_id=loan.id,
                action="Updated Details",
                description=" | ".join(changes),
            )
        )

    db.flush()
    recalculate_loan_state(db, str(loan.id), commit=False)
    db.commit()
    db.refresh(loan)
    return loan


def delete(db: Session, loan_id: UUID) -> bool:
    loan = get_by_id(db, loan_id)
    if not loan:
        return False

    # Collect attachments on this loan AND on all its payments (#32)
    payment_ids = [p.id for p in db.query(Payment.id).filter(Payment.loan_id == loan_id).all()]
    attachments = (
        db.query(Attachment)
        .filter(
            ((Attachment.parent_type == AttachmentParent.loan) & (Attachment.parent_id == loan_id))
            | (
                (Attachment.parent_type == AttachmentParent.payment)
                & (Attachment.parent_id.in_(payment_ids))
                if payment_ids
                else False
            )
        )
        .all()
    )

    paths_to_remove = []
    for att in attachments:
        try:
            paths_to_remove.append(safe_resolve_upload(settings.UPLOAD_DIR, att.file_path))
        except ValueError:
            pass
        db.delete(att)

    db.delete(loan)
    db.commit()

    # Delete files from disk only after DB commit succeeds
    for full_path in paths_to_remove:
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
    return True


def cancel(db: Session, loan_id: UUID) -> Optional[Loan]:
    loan = get_by_id(db, loan_id)
    if not loan:
        return None
    if loan.status == LoanStatus.defaulted:
        raise HTTPException(
            status_code=422,
            detail="Cannot cancel a defaulted loan (bad-debt balance must be preserved)",
        )

    loan.status = LoanStatus.cancelled
    loan.closed_at = date.today()
    loan.balance_due = Decimal("0.00")
    loan.total_interest = Decimal("0.00")
    db.execute(text("DELETE FROM interest_ledger WHERE loan_id = :id"), {"id": str(loan_id)})
    db.add(
        AuditLog(
            loan_id=loan_id,
            action="Cancelled",
            description=f"Loan was manually cancelled. Remaining balance wiped to 0 {loan.currency}.",
        )
    )
    db.commit()
    db.refresh(loan)
    return loan


def get_overdue(db: Session) -> List[dict]:
    result = (
        db.execute(
            text("SELECT * FROM v_loan_summary WHERE status = 'overdue' ORDER BY days_overdue DESC")
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in result]


def get_due_soon(db: Session, days: int = 7) -> List[dict]:
    result = (
        db.execute(
            text(
                "SELECT * FROM v_loan_summary WHERE days_until_due <= :days AND days_until_due IS NOT NULL ORDER BY days_until_due ASC"
            ),
            {"days": days},
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in result]


def write_off(db: Session, loan_id: UUID) -> Optional[Loan]:
    loan = get_by_id(db, loan_id)
    if not loan:
        return None
    if loan.status in (LoanStatus.settled, LoanStatus.cancelled):
        raise HTTPException(
            status_code=422, detail=f"Cannot mark a {loan.status.value} loan as defaulted"
        )

    loan.status = LoanStatus.defaulted
    loan.closed_at = date.today()
    db.flush()
    recalculate_loan_state(db, str(loan_id), commit=False)
    db.add(
        AuditLog(
            loan_id=loan_id,
            action="Defaulted / Bad Debt",
            description="Loan explicitly marked as Defaulted. Remaining balance frozen as an unrecoverable loss.",
        )
    )
    db.commit()
    db.refresh(loan)
    return loan


def _validate_preclose_eligibility(
    db: Session,
    loan: Loan,
    settlement_date: date,
    allow_future: bool = False,
):
    if loan.status in (LoanStatus.settled, LoanStatus.cancelled, LoanStatus.defaulted):
        raise HTTPException(status_code=422, detail=f"Cannot pre-close a {loan.status.value} loan")
    if settlement_date < loan.date_issued:
        raise HTTPException(status_code=422, detail="settlement_date cannot be before date_issued")
    if not allow_future and settlement_date > date.today():
        raise HTTPException(
            status_code=422,
            detail=f"settlement_date ({settlement_date}) cannot be in the future",
        )
    last_pay = db.execute(
        text("SELECT MAX(payment_date) FROM payments WHERE loan_id = :id"),
        {"id": str(loan.id)},
    ).scalar()
    if last_pay and settlement_date < last_pay:
        raise HTTPException(
            status_code=422,
            detail=f"settlement_date ({settlement_date}) cannot be before the last recorded payment ({last_pay})",
        )


def get_preclose_quote(
    db: Session,
    loan_id: UUID,
    settlement_date: date,
    penalty: Decimal = Decimal("0.00"),
    tax_rate: Decimal = Decimal("0.00"),
) -> dict:
    loan = get_by_id(db, loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    _validate_preclose_eligibility(db, loan, settlement_date, allow_future=True)

    # Evaluate exact balance as of settlement_date inside a rolled-back savepoint
    sp = db.begin_nested()
    try:
        recalculate_loan_state(db, str(loan_id), commit=False, as_of=settlement_date)
        row = (
            db.execute(
                text("SELECT balance_due, total_interest FROM loans WHERE id = :id"),
                {"id": str(loan_id)},
            )
            .mappings()
            .first()
        )
        balance_as_of = Decimal(str(row["balance_due"]))
        interest_as_of = Decimal(str(row["total_interest"]))
    finally:
        sp.rollback()

    penalty_tax = calculate_tax(penalty, tax_rate)
    final_payoff = (balance_as_of + penalty + penalty_tax).quantize(Decimal("0.01"))
    return {
        "settlement_date": settlement_date.isoformat(),
        "currency": loan.currency,
        "balance_as_of": str(balance_as_of),
        "interest_as_of": str(interest_as_of),
        "penalty": str(penalty),
        "penalty_tax": str(penalty_tax),
        "final_payoff": str(final_payoff),
    }


def preclose(db: Session, loan_id: UUID, data: LoanPrecloseRequest) -> dict:
    loan = get_by_id(db, loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    _validate_preclose_eligibility(db, loan, data.settlement_date, allow_future=False)

    try:
        pay_method = PaymentMethod(data.method)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid payment method: {data.method}")

    # 1. Add foreclosure fee dated on settlement_date (if any)
    if data.penalty > Decimal("0"):
        fee_ts = datetime.combine(data.settlement_date, time(12, 0), tzinfo=timezone.utc)
        fee_tax = calculate_tax(data.penalty, data.tax_rate)
        db.add(
            LoanFee(
                loan_id=loan_id,
                fee_name="Foreclosure / Pre-Closure Charge",
                amount=data.penalty,
                tax_rate=data.tax_rate,
                tax_amount=fee_tax,
                status=FeeStatus.pending,
                created_at=fee_ts,
            )
        )
        db.flush()

    # 2. Compute exact payoff balance as of settlement_date (incl. penalty + GST)
    recalculate_loan_state(db, str(loan_id), commit=False, as_of=data.settlement_date)
    payoff_amount = Decimal(
        str(
            db.execute(
                text("SELECT balance_due FROM loans WHERE id = :id"), {"id": str(loan_id)}
            ).scalar()
        )
    )

    # 3. Record full settlement payment & audit entry in the same transaction
    if payoff_amount > Decimal("0"):
        db.add(
            Payment(
                loan_id=loan_id,
                amount=payoff_amount,
                payment_date=data.settlement_date,
                method=pay_method,
                reference=data.reference,
                notes=data.notes or "Full Settlement & Pre-Closure",
            )
        )
        db.add(
            AuditLog(
                loan_id=loan_id,
                action="Pre-Closed",
                description=f"Loan pre-closed on {data.settlement_date} with full payoff of {payoff_amount} {loan.currency}.",
            )
        )
        db.flush()

    # 4. Final recalculation marks foreclosure fee PAID and loan SETTLED
    recalculate_loan_state(db, str(loan_id), commit=False, as_of=data.settlement_date)
    db.commit()

    return get_summary_by_id(db, loan_id)
