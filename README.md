# Live Coding Session Marketplace

A peer-to-peer platform where developers monetize their expertise by selling live coding sessions—no middleman, transparent pricing, instant payouts.

## What is this?

Live Coding Session Marketplace connects expert developers with learners who want real-time mentorship and knowledge transfer. Sellers list availability slots with specialized topics (e.g., "React Performance Debugging - $50/hr"), buyers browse and book sessions, and payments are processed instantly via Stripe. Both participants join an auto-generated Zoom meeting with screen sharing enabled, creating a seamless "watch me code" experience that fills the gap between expensive consulting platforms and informal community help.

## Features

- **Seller Dashboard** – Create availability slots, manage bookings, track earnings
- **Buyer Discovery** – Search sessions by topic, skill level, and availability
- **Instant Payments** – Stripe integration with 15% platform fee on successful bookings
- **Auto Meeting Generation** – One-click Zoom meeting creation with screen sharing enabled
- **User Authentication** – Secure login with email verification
- **Booking Management** – Calendar view, cancellation policies, and rating system
- **Transaction History** – Full audit trail for both buyers and sellers

## Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL
- Stripe API keys
- Zoom OAuth credentials

### Installation

1. **Clone and install dependencies:**
   ```bash
   git clone <repo-url>
   cd live-coding-session-marketplace
   python -m venv venv
   source venv/bin/activate
   pip install -e .
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your Stripe, Zoom, and database credentials
   ```

3. **Set up the database:**
   ```bash
   alembic upgrade head
   ```

4. **Run the server:**
   ```bash
   python -m uvicorn src.app.main:app --reload
   ```

The API will be available at `http://localhost:8000`. Visit `/docs` for interactive API documentation.

### Docker

```bash
docker build -t live-coding-marketplace .
docker run -p 8000:8000 --env-file .env live-coding-marketplace
```

## Usage Examples

### List an availability slot (seller)

```python
POST /api/sessions/slots
{
  "title": "React Performance Debugging",
  "description": "Deep dive into React profiling and optimization",
  "topic": "React",
  "rate_per_hour": 50,
  "available_slots": [
    {
      "start_time": "2024-04-15T18:00:00Z",
      "end_time": "2024-04-15T19:00:00Z"
    }
  ]
}
```

### Book a session (buyer)

```python
POST /api/bookings
{
  "slot_id": "abc123",
  "payment_method_id": "pm_xyz789"
}
```

Response includes auto-generated Zoom meeting URL and join credentials.

### Retrieve earnings (seller)

```python
GET /api/sellers/earnings?period=monthly
```

Returns breakdown of completed sessions, platform fees, and net earnings.

## Tech Stack

- **Backend**: FastAPI (Python 3.10+)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Migrations**: Alembic
- **Payments**: Stripe API
- **Video**: Zoom SDK (OAuth + meeting creation)
- **Authentication**: JWT tokens with secure refresh flow
- **Deployment**: Docker + Docker Compose

## License

MIT