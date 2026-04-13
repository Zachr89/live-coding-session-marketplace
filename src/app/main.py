from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from datetime import timedelta

from .config import settings
from .database import get_db
from .models import User, SellerProfile, AvailabilitySlot, Session
from .schemas import (
    UserCreate,
    UserResponse,
    Token,
    SellerProfileCreate,
    SellerProfileResponse,
    AvailabilitySlotCreate,
    AvailabilitySlotResponse,
    BookingCreate,
    SessionResponse,
)
from .auth import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user,
)
from .stripe_service import (
    create_connect_account,
    create_account_link,
    create_checkout_session,
    verify_webhook_signature,
)
from .zoom_service import create_zoom_meeting


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: verify environment variables are set
    required_vars = [
        "DATABASE_URL",
        "SECRET_KEY",
        "STRIPE_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
        "ZOOM_ACCOUNT_ID",
        "ZOOM_CLIENT_ID",
        "ZOOM_CLIENT_SECRET",
    ]
    missing = [var for var in required_vars if not getattr(settings, var, None)]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    yield
    # Shutdown: cleanup if needed


app = FastAPI(
    title="Live Coding Session Marketplace",
    description="P2P marketplace for buying and selling live coding sessions",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ AUTH ENDPOINTS ============


@app.post("/api/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == user_data.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create user
    hashed_password = get_password_hash(user_data.password)
    user = User(
        email=user_data.email,
        hashed_password=hashed_password,
        full_name=user_data.full_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=Token)
async def login(email: str, password: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access_token = create_access_token(data={"sub": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


# ============ SELLER ENDPOINTS ============


@app.post("/api/sellers/profile", response_model=SellerProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_seller_profile(
    profile_data: SellerProfileCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check if profile already exists
    result = await db.execute(
        select(SellerProfile).where(SellerProfile.user_id == current_user.id)
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Seller profile already exists")

    # Create Stripe Connect account
    stripe_account = await create_connect_account(current_user.email)

    # Create profile
    profile = SellerProfile(
        user_id=current_user.id,
        bio=profile_data.bio,
        tech_stack=profile_data.tech_stack,
        hourly_rate_cents=profile_data.hourly_rate_cents,
        stripe_account_id=stripe_account["id"],
        stripe_onboarding_complete=False,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


@app.get("/api/sellers/stripe-onboard")
async def get_stripe_onboard_link(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(SellerProfile).where(SellerProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Seller profile not found")

    if not profile.stripe_account_id:
        raise HTTPException(status_code=400, detail="Stripe account not initialized")

    onboard_url = await create_account_link(profile.stripe_account_id)
    return {"url": onboard_url}


@app.get("/api/sellers", response_model=list[SellerProfileResponse])
async def list_sellers(
    tech_stack: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(SellerProfile).where(SellerProfile.stripe_onboarding_complete == True)
    if tech_stack:
        query = query.where(SellerProfile.tech_stack.contains([tech_stack]))

    result = await db.execute(query)
    return result.scalars().all()


@app.post("/api/sellers/availability", response_model=AvailabilitySlotResponse, status_code=status.HTTP_201_CREATED)
async def create_availability_slot(
    slot_data: AvailabilitySlotCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Get seller profile
    result = await db.execute(
        select(SellerProfile).where(SellerProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Seller profile not found")

    # Validate time range
    if slot_data.start_time >= slot_data.end_time:
        raise HTTPException(status_code=400, detail="Start time must be before end time")

    # Create slot
    slot = AvailabilitySlot(
        seller_id=profile.id,
        start_time=slot_data.start_time,
        end_time=slot_data.end_time,
    )
    db.add(slot)
    await db.commit()
    await db.refresh(slot)
    return slot


@app.get("/api/sellers/{seller_id}/availability", response_model=list[AvailabilitySlotResponse])
async def get_seller_availability(seller_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AvailabilitySlot).where(
            and_(
                AvailabilitySlot.seller_id == seller_id,
                AvailabilitySlot.is_booked == False,
            )
        )
    )
    return result.scalars().all()


# ============ BOOKING ENDPOINTS ============


@app.post("/api/bookings", status_code=status.HTTP_201_CREATED)
async def create_booking(
    booking_data: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Get slot
    result = await db.execute(
        select(AvailabilitySlot).where(AvailabilitySlot.id == booking_data.slot_id)
    )
    slot = result.scalar_one_or_none()
    if not slot:
        raise HTTPException(status_code=404, detail="Availability slot not found")
    if slot.is_booked:
        raise HTTPException(status_code=400, detail="Slot already booked")

    # Get seller profile
    result = await db.execute(select(SellerProfile).where(SellerProfile.id == slot.seller_id))
    seller = result.scalar_one_or_none()
    if not seller or not seller.stripe_onboarding_complete:
        raise HTTPException(status_code=400, detail="Seller payment setup incomplete")

    # Calculate fees
    amount_cents = seller.hourly_rate_cents
    platform_fee_cents = int(amount_cents * (settings.STRIPE_PLATFORM_FEE_PERCENT / 100))

    # Create session record
    session = Session(
        buyer_id=current_user.id,
        seller_id=seller.id,
        slot_id=slot.id,
        amount_cents=amount_cents,
        platform_fee_cents=platform_fee_cents,
        status="pending",
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # Create Stripe checkout
    checkout_session_id = await create_checkout_session(
        amount_cents=amount_cents,
        platform_fee_cents=platform_fee_cents,
        seller_stripe_account_id=seller.stripe_account_id,
        session_id=session.id,
    )

    # Update session with checkout ID
    session.stripe_checkout_session_id = checkout_session_id
    await db.commit()

    return {
        "checkout_url": f"https://checkout.stripe.com/c/pay/{checkout_session_id}",
        "session_id": session.id,
    }


@app.get("/api/bookings/success")
async def booking_success(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Handle Stripe checkout success redirect"""
    result = await db.execute(
        select(Session).where(Session.stripe_checkout_session_id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"message": "Payment successful. You will receive meeting details via email."}


# ============ WEBHOOK ENDPOINTS ============


@app.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    try:
        event = await verify_webhook_signature(payload, sig_header)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Handle checkout.session.completed event
    if event["type"] == "checkout.session.completed":
        checkout_session = event["data"]["object"]
        coding_session_id = int(checkout_session["metadata"]["coding_session_id"])

        # Get session
        result = await db.execute(select(Session).where(Session.id == coding_session_id))
        session = result.scalar_one_or_none()
        if not session:
            return {"error": "Session not found"}

        # Get slot for meeting details
        result = await db.execute(select(AvailabilitySlot).where(AvailabilitySlot.id == session.slot_id))
        slot = result.scalar_one_or_none()

        # Create Zoom meeting
        duration_minutes = int((slot.end_time - slot.start_time).total_seconds() / 60)
        zoom_meeting = await create_zoom_meeting(
            topic="Live Coding Session",
            start_time=slot.start_time,
            duration_minutes=duration_minutes,
        )

        # Update session
        session.status = "paid"
        session.stripe_payment_intent_id = checkout_session["payment_intent"]
        session.zoom_meeting_id = zoom_meeting["meeting_id"]
        session.zoom_join_url = zoom_meeting["join_url"]

        # Mark slot as booked
        slot.is_booked = True

        await db.commit()

    return {"status": "success"}


# ============ SESSION ENDPOINTS ============


@app.get("/api/sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Session).where(Session.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Verify user is buyer or seller
    result = await db.execute(select(SellerProfile).where(SellerProfile.user_id == current_user.id))
    seller_profile = result.scalar_one_or_none()
    seller_id = seller_profile.id if seller_profile else None

    if session.buyer_id != current_user.id and session.seller_id != seller_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this session")

    return session


@app.post("/api/sessions/{session_id}/complete")
async def complete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark session as completed (releases funds to seller)"""
    result = await db.execute(select(Session).where(Session.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Only buyer can mark as completed
    if session.buyer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only buyer can complete session")

    if session.status != "paid":
        raise HTTPException(status_code=400, detail="Session must be in paid status")

    session.status = "completed"
    session.completed_at = datetime.utcnow()
    await db.commit()

    return {"message": "Session completed"}


@app.get("/health")
async def health():
    return {"status": "healthy"}
