from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.loan import (
    DayCountMethod,
    InterestPeriod,
    InterestType,
    LoanDirection,
    LoanStatus,
)
from app.models.payment import PaymentMethod

InstitutionType = Literal["institutional", "non_institutional"]


class LoanBase(BaseModel):
    person_id: UUID
    institution_type: InstitutionType = "non_institutional"
    direction: LoanDirection
    principal: Decimal = Field(..., gt=0, max_digits=15, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    interest_rate: Decimal = Field(default=Decimal("0"), ge=0, max_digits=8, decimal_places=4)
    interest_type: InterestType = InterestType.simple
    interest_period: InterestPeriod = InterestPeriod.yearly
    day_count_method: DayCountMethod = DayCountMethod.actual_365
    tenure_months: Optional[int] = Field(default=None, gt=0, le=600)
    emi_amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=15, decimal_places=2)
    date_issued: date
    emi_start_date: Optional[date] = None
    due_date: Optional[date] = None
    purpose: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_dates(self):
        self.currency = self.currency.upper()
        if self.due_date and self.due_date < self.date_issued:
            raise ValueError("due_date cannot be earlier than date_issued")
        if self.emi_start_date and self.emi_start_date < self.date_issued:
            raise ValueError("emi_start_date cannot be earlier than date_issued")
        return self


class LoanCreate(LoanBase):
    pass


class LoanUpdate(BaseModel):
    institution_type: Optional[InstitutionType] = None
    principal: Optional[Decimal] = Field(default=None, gt=0, max_digits=15, decimal_places=2)
    date_issued: Optional[date] = None
    emi_start_date: Optional[date] = None
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    interest_rate: Optional[Decimal] = Field(default=None, ge=0, max_digits=8, decimal_places=4)
    interest_type: Optional[InterestType] = None
    interest_period: Optional[InterestPeriod] = None
    day_count_method: Optional[DayCountMethod] = None
    tenure_months: Optional[int] = Field(default=None, gt=0, le=600)
    emi_amount: Optional[Decimal] = Field(default=None, gt=0, max_digits=15, decimal_places=2)
    due_date: Optional[date] = None
    status: Optional[LoanStatus] = None
    purpose: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def uppercase_currency(self):
        if self.currency is not None:
            self.currency = self.currency.upper()
        return self


class LoanPrecloseRequest(BaseModel):
    settlement_date: date
    penalty: Decimal = Field(default=Decimal("0"), ge=0, max_digits=15, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    method: PaymentMethod = PaymentMethod.bank_transfer
    reference: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None


class LoanResponse(LoanBase):
    id: UUID
    status: LoanStatus
    closed_at: Optional[date] = None
    total_paid: Decimal
    total_interest: Decimal
    balance_due: Decimal
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class LoanSummary(LoanResponse):
    person_name: str
    person_nickname: Optional[str]
    person_phone: Optional[str]
    person_relationship: str
    days_overdue: Optional[int]
    days_until_due: Optional[int]
