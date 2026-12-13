from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.payment import PaymentMethod


class PaymentBase(BaseModel):
    loan_id: UUID
    amount: Decimal = Field(..., gt=0, max_digits=15, decimal_places=2)
    payment_date: date
    method: PaymentMethod = PaymentMethod.cash
    reference: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None
    tax_rate: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    tax_amount: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, max_digits=15, decimal_places=2
    )
    principal_component: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, max_digits=15, decimal_places=2
    )
    interest_component: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, max_digits=15, decimal_places=2
    )
    fee_component: Optional[Decimal] = Field(
        default=Decimal("0"), ge=0, max_digits=15, decimal_places=2
    )
    is_manual: Optional[bool] = False


class PaymentCreate(PaymentBase):
    @model_validator(mode="after")
    def validate_manual_split(self):
        if self.is_manual:
            prin = self.principal_component or Decimal("0")
            intr = self.interest_component or Decimal("0")
            fees = self.fee_component or Decimal("0")
            tax = self.tax_amount or Decimal("0")
            total_parts = prin + intr + fees + tax
            if abs(total_parts - self.amount) > Decimal("0.01"):
                raise ValueError(
                    f"Manual components (principal {prin} + interest {intr} + fees {fees} + tax {tax} = {total_parts}) "
                    f"must equal payment amount ({self.amount})"
                )
        return self


class PaymentUpdate(BaseModel):
    amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=15, decimal_places=2)
    payment_date: Optional[date] = None
    method: Optional[PaymentMethod] = None
    reference: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None
    tax_rate: Optional[Decimal] = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    tax_amount: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    principal_component: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    interest_component: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    fee_component: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    is_manual: Optional[bool] = None


class PaymentResponse(PaymentBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
