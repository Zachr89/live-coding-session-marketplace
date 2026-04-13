from datetime import datetime
from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str


class SellerProfileCreate(BaseModel):
    bio: str
    tech_stack: list[str]
    hourly_rate_cents: int


class SellerProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    bio: str
    tech_stack: list[str]
    hourly_rate_cents: int
    stripe_onboarding_complete: bool
    created_at: datetime


class AvailabilitySlotCreate(BaseModel):
    start_time: datetime
    end_time: datetime


class AvailabilitySlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seller_id: int
    start_time: datetime
    end_time: datetime
    is_booked: bool
    created_at: datetime


class BookingCreate(BaseModel):
    slot_id: int


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    buyer_id: int
    seller_id: int
    slot_id: int
    amount_cents: int
    platform_fee_cents: int
    zoom_meeting_id: Optional[str]
    zoom_join_url: Optional[str]
    status: str
    created_at: datetime
    completed_at: Optional[datetime]
