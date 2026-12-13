from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.loan_fee import FeeStatus


class LoanFeeBase(BaseModel):
    loan_id: UUID
    fee_name: str = Field(..., min_length=1, max_length=100)
    amount: Decimal = Field(..., gt=0, max_digits=15, decimal_places=2)
    status: FeeStatus = FeeStatus.pending
    tax_rate: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    tax_amount: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, max_digits=15, decimal_places=2
    )
    created_at: Optional[datetime] = None


class LoanFeeCreate(LoanFeeBase):
    pass


class LoanFeeUpdate(BaseModel):
    fee_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=15, decimal_places=2)
    status: Optional[FeeStatus] = None
    tax_rate: Optional[Decimal] = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    tax_amount: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )


class LoanFeeResponse(LoanFeeBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
