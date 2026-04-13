import stripe
from .config import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


async def create_connect_account(email: str) -> dict:
    """Create Stripe Connect Express account for seller"""
    account = stripe.Account.create(
        type="express",
        email=email,
        capabilities={
            "card_payments": {"requested": True},
            "transfers": {"requested": True},
        },
    )
    return account


async def create_account_link(account_id: str) -> str:
    """Generate onboarding link for Stripe Connect account"""
    account_link = stripe.AccountLink.create(
        account=account_id,
        refresh_url=f"{settings.FRONTEND_URL}/seller/stripe-refresh",
        return_url=f"{settings.FRONTEND_URL}/seller/stripe-return",
        type="account_onboarding",
    )
    return account_link.url


async def create_checkout_session(
    amount_cents: int,
    platform_fee_cents: int,
    seller_stripe_account_id: str,
    session_id: int,
) -> str:
    """Create Stripe Checkout session with Connect application fee"""
    checkout_session = stripe.checkout.Session.create(
        payment_method_types=["card"],
        line_items=[
            {
                "price_data": {
                    "currency": "usd",
                    "unit_amount": amount_cents,
                    "product_data": {
                        "name": "Live Coding Session",
                        "description": "1-on-1 live coding mentorship session",
                    },
                },
                "quantity": 1,
            }
        ],
        mode="payment",
        success_url=f"{settings.FRONTEND_URL}/booking/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{settings.FRONTEND_URL}/booking/cancel",
        metadata={"coding_session_id": str(session_id)},
        payment_intent_data={
            "application_fee_amount": platform_fee_cents,
            "transfer_data": {
                "destination": seller_stripe_account_id,
            },
        },
    )
    return checkout_session.id


async def verify_webhook_signature(payload: bytes, sig_header: str) -> dict:
    """Verify Stripe webhook signature and return event"""
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
        return event
    except ValueError:
        raise ValueError("Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise ValueError("Invalid signature")
