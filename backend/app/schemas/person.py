from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models.person import EntityType, KYCStatus, RelationshipTag


class PersonBase(BaseModel):
    entity_type: Optional[EntityType] = EntityType.individual
    full_name: str = Field(..., min_length=1, max_length=200)
    nickname: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    relationship: RelationshipTag = RelationshipTag.other
    address: Optional[str] = None
    national_id: Optional[str] = None
    notes: Optional[str] = None
    dob: Optional[date] = None
    id_expiry: Optional[date] = None
    trust_score: Optional[int] = Field(default=50, ge=0, le=100)
    kyc_status: Optional[KYCStatus] = KYCStatus.pending
    emergency_contact: Optional[str] = None


class PersonCreate(PersonBase):
    pass


class PersonUpdate(BaseModel):
    entity_type: Optional[EntityType] = None
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    nickname: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    relationship: Optional[RelationshipTag] = None
    address: Optional[str] = None
    national_id: Optional[str] = None
    notes: Optional[str] = None
    dob: Optional[date] = None
    id_expiry: Optional[date] = None
    trust_score: Optional[int] = Field(default=None, ge=0, le=100)
    kyc_status: Optional[KYCStatus] = None
    emergency_contact: Optional[str] = None


class PersonResponse(PersonBase):
    id: UUID
    is_archived: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PersonWithStats(PersonResponse):
    total_lent: float = 0.0
    total_borrowed: float = 0.0
    net_balance: float = 0.0
    active_loans: int = 0
