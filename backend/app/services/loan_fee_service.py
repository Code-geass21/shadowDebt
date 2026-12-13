from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.loan import Loan, LoanStatus
from app.models.loan_fee import LoanFee
from app.schemas.loan_fee import LoanFeeCreate, LoanFeeUpdate
from app.services.recalculation_service import recalculate_loan_state


def get_by_loan(db: Session, loan_id: UUID) -> List[LoanFee]:
    return db.query(LoanFee).filter(LoanFee.loan_id == loan_id).all()


def create(db: Session, data: LoanFeeCreate) -> LoanFee:
    loan = db.query(Loan).filter(Loan.id == data.loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    if loan.status in (LoanStatus.cancelled, LoanStatus.defaulted):
        raise HTTPException(
            status_code=422,
            detail=f"Cannot add fees to a {loan.status.value} loan",
        )
    if data.created_at is not None and data.created_at.date() > date.today():
        raise HTTPException(
            status_code=422,
            detail=f"Fee date ({data.created_at.date()}) cannot be in the future",
        )

    payload = data.model_dump(exclude_none=True)
    fee = LoanFee(**payload)
    db.add(fee)
    db.add(
        AuditLog(
            loan_id=fee.loan_id,
            action="Fee Applied",
            description=f"A {fee.fee_name} of {fee.amount} was charged to the loan.",
        )
    )
    db.flush()
    recalculate_loan_state(db, str(fee.loan_id), commit=False)
    db.commit()
    db.refresh(fee)
    return fee


def update(db: Session, fee_id: UUID, data: LoanFeeUpdate) -> Optional[LoanFee]:
    fee = db.query(LoanFee).filter(LoanFee.id == fee_id).first()
    if not fee:
        return None

    changes = []
    for key, new_val in data.model_dump(exclude_unset=True).items():
        old_val = getattr(fee, key)
        if str(old_val) != str(new_val):
            clean_name = key.replace("_", " ").title()
            changes.append(f"{clean_name}: {old_val} -> {new_val}")
        setattr(fee, key, new_val)

    if changes:
        db.add(
            AuditLog(
                loan_id=fee.loan_id,
                action="Fee Edited",
                description=" | ".join(changes),
            )
        )

    db.flush()
    recalculate_loan_state(db, str(fee.loan_id), commit=False)
    db.commit()
    db.refresh(fee)
    return fee


def delete(db: Session, fee_id: UUID) -> bool:
    fee = db.query(LoanFee).filter(LoanFee.id == fee_id).first()
    if not fee:
        return False

    loan_id_str = str(fee.loan_id)
    db.add(
        AuditLog(
            loan_id=fee.loan_id,
            action="Fee Deleted",
            description=f"Deleted charge '{fee.fee_name}' of amount {fee.amount}",
        )
    )
    db.delete(fee)
    db.flush()
    recalculate_loan_state(db, loan_id_str, commit=False)
    db.commit()
    return True
