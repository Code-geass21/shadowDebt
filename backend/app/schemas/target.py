from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class TargetBase(BaseModel):
    scope: Literal["global", "loan"]
    loan_id: Optional[UUID] = None
    monthly_amount: Decimal = Field(..., gt=0, max_digits=15, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_scope(self):
        self.currency = self.currency.upper()
        if self.scope == "loan" and not self.loan_id:
            raise ValueError("loan_id is required when scope is 'loan'")
        if self.scope == "global" and self.loan_id is not None:
            raise ValueError("loan_id must be null when scope is 'global'")
        return self


class TargetCreate(TargetBase):
    pass


class TargetUpdate(BaseModel):
    monthly_amount: Optional[Decimal] = Field(
        default=None, gt=0, max_digits=15, decimal_places=2
    )
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class TargetResponse(TargetBase):
    id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
