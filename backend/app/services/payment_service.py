from datetime import date
from decimal import Decimal
import os
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models.attachment import Attachment, AttachmentParent
from app.models.audit_log import AuditLog
from app.models.loan import Loan, LoanStatus
from app.models.payment import Payment
from app.schemas.payment import PaymentCreate, PaymentUpdate
from app.services.recalculation_service import recalculate_loan_state
from app.utils.files import safe_resolve_upload


def get_by_loan(db: Session, loan_id: UUID) -> List[Payment]:
    return (
        db.query(Payment)
        .filter(Payment.loan_id == loan_id)
        .order_by(Payment.payment_date.desc(), Payment.created_at.desc())
        .all()
    )


def get_by_id(db: Session, payment_id: UUID) -> Optional[Payment]:
    return db.query(Payment).filter(Payment.id == payment_id).first()


def create(db: Session, data: PaymentCreate) -> Payment:
    loan = db.query(Loan).filter(Loan.id == data.loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    if loan.status in (LoanStatus.cancelled, LoanStatus.defaulted, LoanStatus.settled):
        raise HTTPException(
            status_code=422,
            detail=f"Cannot add a payment to a {loan.status.value} loan",
        )
    if data.payment_date < loan.date_issued:
        raise HTTPException(
            status_code=422,
            detail=f"payment_date ({data.payment_date}) cannot be before loan date_issued ({loan.date_issued})",
        )
    if data.payment_date > date.today():
        raise HTTPException(
            status_code=422,
            detail=f"payment_date ({data.payment_date}) cannot be in the future",
        )

    payment = Payment(**data.model_dump())
    db.add(payment)
    db.add(
        AuditLog(
            loan_id=payment.loan_id,
            action="payment_added",
            description=f"Payment of {payment.amount} recorded via {payment.method.value} on {payment.payment_date}",
        )
    )
    db.flush()
    recalculate_loan_state(db, str(payment.loan_id), commit=False)
    db.commit()
    db.refresh(payment)
    return payment


def update(db: Session, payment_id: UUID, data: PaymentUpdate) -> Optional[Payment]:
    payment = get_by_id(db, payment_id)
    if not payment:
        return None

    loan = db.query(Loan).filter(Loan.id == payment.loan_id).first()
    if loan and loan.status in (LoanStatus.cancelled, LoanStatus.defaulted):
        raise HTTPException(
            status_code=422,
            detail=f"Cannot edit payments on a {loan.status.value} loan",
        )

    changes = []
    for field, new_val in data.model_dump(exclude_unset=True).items():
        old_val = getattr(payment, field)
        if str(old_val) != str(new_val):
            clean_name = field.replace("_", " ").title()
            changes.append(f"{clean_name}: {old_val} -> {new_val}")
        setattr(payment, field, new_val)

    if loan and payment.payment_date < loan.date_issued:
        raise HTTPException(
            status_code=422,
            detail=f"payment_date ({payment.payment_date}) cannot be before loan date_issued ({loan.date_issued})",
        )
    if payment.payment_date > date.today():
        raise HTTPException(
            status_code=422,
            detail=f"payment_date ({payment.payment_date}) cannot be in the future",
        )

    if payment.is_manual:
        prin = Decimal(str(payment.principal_component or 0))
        intr = Decimal(str(payment.interest_component or 0))
        fees = Decimal(str(payment.fee_component or 0))
        tax = Decimal(str(payment.tax_amount or 0))
        amt = Decimal(str(payment.amount))
        if abs((prin + intr + fees + tax) - amt) > Decimal("0.01"):
            raise HTTPException(
                status_code=422,
                detail="Manual components (principal + interest + fees + tax) must equal payment amount",
            )

    if changes:
        db.add(
            AuditLog(
                loan_id=payment.loan_id,
                action="Payment Edited",
                description=" | ".join(changes),
            )
        )

    db.flush()
    recalculate_loan_state(db, str(payment.loan_id), commit=False)
    db.commit()
    db.refresh(payment)
    return payment


def delete(db: Session, payment_id: UUID) -> bool:
    payment = get_by_id(db, payment_id)
    if not payment:
        return False

    loan = db.query(Loan).filter(Loan.id == payment.loan_id).first()
    if loan and loan.status in (LoanStatus.cancelled, LoanStatus.defaulted):
        raise HTTPException(
            status_code=422,
            detail=f"Cannot delete payments on a {loan.status.value} loan",
        )

    # Collect attachments linked to this payment (#80)
    attachments = (
        db.query(Attachment)
        .filter(
            Attachment.parent_type == AttachmentParent.payment,
            Attachment.parent_id == payment_id,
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

    loan_id_str = str(payment.loan_id)
    db.add(
        AuditLog(
            loan_id=payment.loan_id,
            action="Payment Deleted",
            description=f"Deleted a payment of {payment.amount} (Originally recorded on: {payment.payment_date})",
        )
    )
    db.delete(payment)
    db.flush()
    recalculate_loan_state(db, loan_id_str, commit=False)
    db.commit()

    # Unlink files only after DB commit succeeds
    for full_path in paths_to_remove:
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
    return True
