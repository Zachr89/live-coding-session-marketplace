from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Boolean,
    ForeignKey,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    seller_profile = relationship("SellerProfile", back_populates="user", uselist=False)
    bought_sessions = relationship("Session", foreign_keys="[Session.buyer_id]", back_populates="buyer")


class SellerProfile(Base):
    __tablename__ = "seller_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    bio = Column(Text, nullable=False)
    tech_stack = Column(ARRAY(String), nullable=False)
    hourly_rate_cents = Column(Integer, nullable=False)
    stripe_account_id = Column(String(255), nullable=True)
    stripe_onboarding_complete = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="seller_profile")
    availability_slots = relationship("AvailabilitySlot", back_populates="seller")
    sold_sessions = relationship("Session", foreign_keys="[Session.seller_id]", back_populates="seller")


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("seller_profiles.id", ondelete="CASCADE"), nullable=False)
    start_time = Column(DateTime, nullable=False, index=True)
    end_time = Column(DateTime, nullable=False)
    is_booked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    seller = relationship("SellerProfile", back_populates="availability_slots")
    session = relationship("Session", back_populates="slot", uselist=False)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    seller_id = Column(Integer, ForeignKey("seller_profiles.id", ondelete="CASCADE"), nullable=False)
    slot_id = Column(Integer, ForeignKey("availability_slots.id", ondelete="CASCADE"), unique=True, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    platform_fee_cents = Column(Integer, nullable=False)
    stripe_checkout_session_id = Column(String(255), nullable=True, index=True)
    stripe_payment_intent_id = Column(String(255), nullable=True)
    zoom_meeting_id = Column(String(255), nullable=True)
    zoom_join_url = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="pending")  # pending, paid, completed, cancelled
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    completed_at = Column(DateTime, nullable=True)

    buyer = relationship("User", foreign_keys=[buyer_id], back_populates="bought_sessions")
    seller = relationship("SellerProfile", foreign_keys=[seller_id], back_populates="sold_sessions")
    slot = relationship("AvailabilitySlot", back_populates="session")
